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

def sanitize_filename(filename: str) -> str:
    filename = os.path.basename(filename)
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
        # We run the flask app without reloader to prevent issues
        app.run(host="0.0.0.0", port=self.port, debug=False, use_reloader=False)

    def stop(self):
        # Flask development server doesn't have a built-in clean shutdown from another thread.
        # However, since it runs as a daemon thread, it will die when the main app exits.
        # To truly stop and restart within the same process lifecycle easily without werkzeug's complex shutdown,
        # we'd normally just let it run and reject requests, or use a WSGI server like Waitress.
        # For simplicity in this script, we just clear the UPLOAD_FOLDER so it stops accepting files,
        # but the port remains bound.
        global UPLOAD_FOLDER
        UPLOAD_FOLDER = None

    def is_running(self) -> bool:
        return self.server_thread is not None and self.server_thread.is_alive()
