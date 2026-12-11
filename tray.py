import pystray
from PIL import Image, ImageDraw
import os
from pathlib import Path
import subprocess
import tempfile
import threading

from config import load_config, save_config
import startup
from server import READY_MARKER, ServerManager
from tunnel import CloudflareTunnel, TunnelRateLimited
from notifier import notify_error


class TrayApp:
    def __init__(self):
        self.config = load_config()
        if not self.config.get("upload_folder"):
            folder = Path.home() / "Downloads" / "전자칠판 수신"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                self.config["upload_folder"] = str(folder)
                save_config(self.config)
            except OSError:
                pass
        self.server = ServerManager()
        self.tunnel = CloudflareTunnel(ready_marker=READY_MARKER)
        self.qr_proc = None
        self._collection_lock = threading.Lock()
        self._pending_start = None
        self._show_when_ready = False
        self._quitting = False
        
        self.icon = None
        self.active_image = self._create_image('green')
        self.inactive_image = self._create_image('gray')

    def _create_image(self, color):
        image = Image.new('RGB', (64, 64), color='white')
        dc = ImageDraw.Draw(image)
        dc.rectangle(
            (8, 8, 56, 56),
            fill=color,
            outline='black'
        )
        return image

    def run(self):
        self.icon = pystray.Icon(
            "EBoardReceiver",
            self.active_image if self.config.get("is_collecting") else self.inactive_image,
            "전자칠판 파일 수신기",
            menu=self._build_menu()
        )
        if self.config.get("is_collecting") and self.config.get("upload_folder"):
            self._request_collection(show_qr=False)
        self.icon.run()

    def _build_menu(self):
        menu_items = [
            pystray.MenuItem("📁 폴더 지정...", self._on_select_folder)
        ]
        
        folder = self.config.get("upload_folder")
        if folder:
            folder_name = os.path.basename(folder)
            submenu = pystray.Menu(
                pystray.MenuItem("수집 끝내기", self._on_stop_collection),
                pystray.MenuItem(
                    "공개 QR 연결 중…" if self._pending_start else "QR 보기",
                    self._on_show_qr,
                ),
            )
            menu_items.append(
                pystray.MenuItem(f"📂 저장 폴더: {folder_name}", submenu)
            )
        else:
            menu_items.append(
                pystray.MenuItem("📂 저장 폴더 미지정", None, enabled=False)
            )

        menu_items.append(pystray.Menu.SEPARATOR)
        
        menu_items.append(
            pystray.MenuItem(
                "🚀 Windows 시작 시 자동 실행",
                self._on_toggle_autostart,
                checked=lambda item: startup.is_enabled()
            )
        )
        
        menu_items.append(pystray.Menu.SEPARATOR)
        menu_items.append(pystray.MenuItem("❌ 종료", self._on_quit))
        
        return pystray.Menu(*menu_items)

    def _update_menu(self):
        if self.icon:
            self.icon.menu = self._build_menu()
            self.icon.icon = self.active_image if self.config.get("is_collecting") else self.inactive_image

    def _on_select_folder(self, icon, item):
        def _select():
            try:
                with tempfile.TemporaryDirectory(prefix="eboard-folder-") as temporary:
                    selection = Path(temporary, "selection.txt")
                    subprocess.run(
                        [*startup.app_command(), "--folder-picker", str(selection)],
                        creationflags=subprocess.CREATE_NO_WINDOW,
                        check=True,
                    )
                    if not selection.is_file():
                        return
                    folder_selected = selection.read_text(encoding="utf-8")
                folder = os.path.normpath(folder_selected)
                with self._collection_lock:
                    if self._quitting:
                        return
                    if self._pending_start or self.config.get("is_collecting"):
                        self.server.start(folder, self.config["port"])
                    self.config["upload_folder"] = folder
                    save_config(self.config)
                    self._update_menu()
            except Exception as error:
                notify_error(f"수신 폴더를 변경하지 못했습니다. {error}")
                
        threading.Thread(target=_select, daemon=True).start()

    def _on_show_qr(self, icon, item):
        self._request_collection(show_qr=True)

    def _request_collection(self, show_qr):
        with self._collection_lock:
            if self._quitting:
                return
            self._show_when_ready |= show_qr
            if self._pending_start is not None:
                return
            cancel = self._pending_start = threading.Event()
            self._update_menu()
        threading.Thread(target=self._start_collection, args=(cancel,), daemon=True).start()

    def _start_collection(self, cancel):
        try:
            with self._collection_lock:
                if cancel.is_set():
                    return
                port = self.config["port"]
                self.server.start(self.config["upload_folder"], port)
            url = self.tunnel.start(port, cancel=cancel)
        except Exception as error:
            with self._collection_lock:
                if cancel.is_set():
                    return
                self._pending_start = None
                self._show_when_ready = False
                self.server.stop()
                self._close_qr()
                self.config["is_collecting"] = False
                save_config(self.config)
                self._update_menu()
            if isinstance(error, TunnelRateLimited):
                notify_error(f"{error} 자동 재시도를 마쳤습니다. 잠시 후 QR 보기를 다시 눌러 주세요.")
            else:
                notify_error(f"QR 연결 실패. {error}")
            return

        with self._collection_lock:
            if cancel.is_set():
                return
            self._pending_start = None
            show_qr = self._show_when_ready
            self._show_when_ready = False
            self.config["is_collecting"] = True
            save_config(self.config)
            self._update_menu()
            if show_qr:
                try:
                    self._close_qr()
                    self.qr_proc = subprocess.Popen(
                        [*startup.app_command(), "--qr-window", url],
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                except OSError as error:
                    notify_error(f"QR 창을 열 수 없습니다. {error}")

    def _close_qr(self):
        if self.qr_proc and self.qr_proc.poll() is None:
            self.qr_proc.terminate()
        self.qr_proc = None

    def _stop_collection(self):
        if self._pending_start is not None:
            self._pending_start.set()
            self._pending_start = None
        self._show_when_ready = False
        self.server.stop()
        self.tunnel.stop()
        self._close_qr()

    def _on_stop_collection(self, icon, item):
        with self._collection_lock:
            self._stop_collection()
            self.config["is_collecting"] = False
            save_config(self.config)
            self._update_menu()

    def _on_toggle_autostart(self, icon, item):
        with self._collection_lock:
            if startup.is_enabled():
                startup.disable()
            else:
                startup.enable()
            self.config["autostart"] = startup.is_enabled()
            save_config(self.config)
            self._update_menu()

    def _on_quit(self, icon, item):
        with self._collection_lock:
            self._quitting = True
            self._stop_collection()
        icon.stop()
