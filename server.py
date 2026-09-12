import os
import threading
from flask import Flask, request, render_template, jsonify
from werkzeug.utils import secure_filename
from notifier import notify_file_received

import sys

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

def get_unique_filename(folder: str, filename: str) -> str:
    base, ext = os.path.splitext(filename)
    counter = 1
    new_filename = filename
    while os.path.exists(os.path.join(folder, new_filename)):
        new_filename = f"{base}({counter}){ext}"
        counter += 1
    return new_filename

@app.route("/")
def index():
    resp = app.make_response(render_template("upload.html"))
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "-1"
    return resp

import re
import unicodedata

# 보안: 최대 파일 업로드 용량을 5GB로 제한 (메모리 고갈 및 디스크 꽉 참 DoS 방지)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024 * 1024

def sanitize_filename(filename: str) -> str:
    # iOS/Mac 환경의 자소 분리(NFD)를 Windows 표준(NFC)으로 변환 (한글 깨짐 해결)
    filename = unicodedata.normalize('NFC', filename)
    filename = os.path.basename(filename) # 디렉터리 탐색(Path Traversal) 공격 방어
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    return filename

@app.route("/upload", methods=["POST"])
def upload_file():
    if not UPLOAD_FOLDER or not os.path.exists(UPLOAD_FOLDER):
        return jsonify({"error": "Upload folder is not configured or does not exist."}), 400

    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if file:
        original_filename = file.filename
        _, ext = os.path.splitext(original_filename)
        
        custom_name = request.form.get('custom_filename')
        if custom_name:
            filename = custom_name + ext
        else:
            filename = original_filename
            
        filename = sanitize_filename(filename)
        if not filename:
             filename = "uploaded_file"

        
        unique_filename = get_unique_filename(UPLOAD_FOLDER, filename)
        save_path = os.path.join(UPLOAD_FOLDER, unique_filename)
        
        try:
            file.save(save_path)
            folder_name = os.path.basename(UPLOAD_FOLDER)
            notify_file_received(unique_filename, folder_name)
            return jsonify({"success": True, "message": "File uploaded successfully"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

class ServerManager:
    def __init__(self):
        self.server_thread = None
        self.port = 8787

    def start(self, folder: str, port: int):
        global UPLOAD_FOLDER
        UPLOAD_FOLDER = folder
        self.port = port
        
        if self.is_running():
            return

        self.server_thread = threading.Thread(target=self._run_server, daemon=True)
        self.server_thread.start()

    def _run_server(self):
        # We run the flask app using Waitress (production WSGI server) instead of the dev server
        # This provides better concurrency handling and mitigates basic HTTP attacks
        import waitress
        # threads=10 allows up to 10 concurrent file uploads
        waitress.serve(app, host="0.0.0.0", port=self.port, threads=10, _quiet=True)

    def stop(self):
        global UPLOAD_FOLDER
        UPLOAD_FOLDER = None

    def is_running(self) -> bool:
        return self.server_thread is not None and self.server_thread.is_alive()
