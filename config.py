import json
import os
import tempfile
import threading
from pathlib import Path
import logging

CONFIG_DIR = Path(os.environ.get("APPDATA", "")) / "EBoardReceiver"
CONFIG_FILE = CONFIG_DIR / "config.json"
_write_lock = threading.Lock()

DEFAULT_CONFIG = {
    "upload_folder": None,
    "port": 8787,
    "autostart": True,
    "is_collecting": False
}

def _ensure_dir():
    if not CONFIG_DIR.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)

def load_config() -> dict:
    _ensure_dir()
    if not CONFIG_FILE.exists():
        return DEFAULT_CONFIG.copy()
    
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Merge with defaults
            config = DEFAULT_CONFIG.copy()
            config.update(data)
            return config
    except Exception:
        return DEFAULT_CONFIG.copy()

def save_config(config: dict):
    _ensure_dir()
    with _write_lock:
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=CONFIG_DIR, mode="w", encoding="utf-8", delete=False
            ) as f:
                temporary_path = Path(f.name)
                json.dump(config, f, indent=4, ensure_ascii=False)
            temporary_path.replace(CONFIG_FILE)
        except OSError:
            logging.exception("Could not save EBoard Receiver configuration")
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
