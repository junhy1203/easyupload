import os
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import unicodedata
from urllib.parse import unquote

from flask import Flask, request, render_template, jsonify
import waitress

from notifier import notify_file_received

if getattr(sys, 'frozen', False):
    template_folder = os.path.join(sys._MEIPASS, 'templates')
    app = Flask(__name__, template_folder=template_folder)
else:
    app = Flask(__name__)
# Configure Flask to be quiet
import logging
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

UPLOAD_FOLDER = None
READY_MARKER = secrets.token_urlsafe(24)


@app.get("/_eboard/ready")
def ready():
    if not UPLOAD_FOLDER:
        return "", 503
    return READY_MARKER, 200, {"Cache-Control": "no-store"}

@app.route("/")
def index():
    resp = app.make_response(render_template("upload.html"))
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "-1"
    return resp

app.config["MAX_CONTENT_LENGTH"] = 1024**3
RESERVED_NAMES = re.compile(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]", re.I)

def sanitize_filename(filename: str) -> str:
    filename = unicodedata.normalize("NFC", filename)
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", filename).strip(" .")
    if not filename:
        return "uploaded_file"
    base, ext = os.path.splitext(filename)
    # Leave room for the duplicate suffix in a Windows path component.
    ext = ext.encode("utf-16-le")[:120].decode("utf-16-le", errors="ignore").rstrip(" .")
    available = 480 - len(ext.encode("utf-16-le"))
    base = base.encode("utf-16-le")[:available].decode("utf-16-le", errors="ignore").rstrip(" .")
    filename = base + ext
    if RESERVED_NAMES.fullmatch(filename.partition(".")[0].rstrip(" ")):
        filename = "_" + filename
    return filename


def save_upload(folder, filename, stream):
    base, ext = os.path.splitext(filename)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".upload-", suffix=".part", delete=False) as output:
            temporary_path = output.name
            shutil.copyfileobj(stream, output, length=256 * 1024)

        candidate = filename
        counter = 1
        while True:
            destination = os.path.join(folder, candidate)
            try:
                if os.name == "nt":
                    os.rename(temporary_path, destination)
                    temporary_path = None
                else:
                    os.link(temporary_path, destination)
                return candidate
            except FileExistsError:
                candidate = f"{base}({counter}){ext}"
                counter += 1
    finally:
        if temporary_path is not None:
            os.unlink(temporary_path)


@app.errorhandler(413)
def file_too_large(_error):
    return jsonify(error="파일이 허용된 크기를 초과했습니다."), 413


@app.route("/upload", methods=["POST"])
def upload_file():
    folder = UPLOAD_FOLDER
    if not folder or not os.path.isdir(folder):
        return jsonify(error="파일 수집이 중지되었거나 저장 폴더가 없습니다."), 400

    if request.mimetype == "application/octet-stream":
        try:
            original_filename = unquote(request.headers.get("X-Upload-Filename", ""), errors="strict")
            custom_name = unquote(request.headers.get("X-Upload-Custom-Name", ""), errors="strict")
        except UnicodeError:
            return jsonify(error="파일 이름 인코딩이 올바르지 않습니다."), 400
        stream = request.stream
    else:
        file = request.files.get("file")
        if file is None:
            return jsonify(error="전송할 파일이 없습니다."), 400
        original_filename = file.filename
        custom_name = request.form.get("custom_filename")
        stream = file.stream

    if not original_filename:
        return jsonify(error="파일 이름이 없습니다."), 400

    extension = os.path.splitext(original_filename)[1]
    filename = sanitize_filename(custom_name + extension if custom_name else original_filename)
    try:
        saved_name = save_upload(folder, filename, stream)
    except OSError:
        app.logger.exception("Upload could not be saved")
        return jsonify(error="파일을 저장하지 못했습니다. 저장 폴더와 디스크 공간을 확인하세요."), 500
    notify_file_received(saved_name, os.path.basename(folder))
    return jsonify(success=True, message="File uploaded successfully", filename=saved_name)

class ServerManager:
    def __init__(self):
        self.server_thread = None
        self.port = 8787
        self._lock = threading.Lock()

    def start(self, folder: str, port: int):
        global UPLOAD_FOLDER
        if not folder or not os.path.isdir(folder):
            raise ValueError("먼저 사용할 수 있는 저장 폴더를 선택하세요.")
        port = int(port)
        with self._lock:
            if not self.is_running():
                # Bind before Waitress starts workers so a port conflict consumes no threads.
                listener = socket.socket()
                try:
                    if os.name == "nt":
                        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    listener.bind(("127.0.0.1", port))
                    httpd = waitress.create_server(
                        app,
                        sockets=[listener],
                        threads=4,
                        max_request_body_size=app.config["MAX_CONTENT_LENGTH"],
                    )
                except Exception:
                    listener.close()
                    raise
                self.port = int(httpd.effective_port)
                self.server_thread = threading.Thread(target=httpd.run, daemon=True)
                self.server_thread.start()
            elif self.port != port:
                raise ValueError("실행 중인 수신 서버의 포트를 변경할 수 없습니다.")
            UPLOAD_FOLDER = folder

    def stop(self):
        global UPLOAD_FOLDER
        with self._lock:
            UPLOAD_FOLDER = None

    def is_running(self) -> bool:
        return self.server_thread is not None and self.server_thread.is_alive()
