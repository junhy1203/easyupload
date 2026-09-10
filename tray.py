import pystray
from PIL import Image, ImageDraw
import os
import threading
from tkinter import filedialog, Tk

from config import load_config, save_config
import startup
from server import ServerManager
from tunnel import CloudflareTunnel
from qr_window import QRWindow
from notifier import notify_error

class TrayApp:
    def __init__(self):
        self.config = load_config()
        self.server = ServerManager()
        self.tunnel = CloudflareTunnel()
        self.qr_proc = None
        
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
        # Initial check to start if it was collecting before
        if self.config.get("is_collecting", False) and self.config.get("upload_folder"):
            self._start_collection_silent()

        self.icon = pystray.Icon(
            "EBoardReceiver",
            self.active_image if self.config.get("is_collecting") else self.inactive_image,
            "전자칠판 파일 수신기",
            menu=self._build_menu()
        )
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
                pystray.MenuItem("QR 보기", self._on_show_qr)
            )
            menu_items.append(
                pystray.MenuItem(f"📂 현재 수집중인 파일: {folder_name}", submenu)
            )
        else:
            menu_items.append(
                pystray.MenuItem("📂 현재 수집중인 파일 (폴더 미지정)", None, enabled=False)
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
            import sys
            import subprocess
            proc = subprocess.Popen([sys.executable, "--folder-picker"], stdout=subprocess.PIPE, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            folder_selected, _ = proc.communicate()
            folder_selected = folder_selected.strip()
            
            if folder_selected:
                folder_selected = os.path.normpath(folder_selected)
                self.config["upload_folder"] = folder_selected
                save_config(self.config)
                self._update_menu()
                
        threading.Thread(target=_select, daemon=True).start()

    def _start_collection_silent(self):
        folder = self.config.get("upload_folder")
        port = self.config.get("port", 8787)
        if folder:
            self.server.start(folder, port)
            try:
                threading.Thread(target=self.tunnel.start, args=(port,), daemon=True).start()
            except Exception as e:
                print(f"Silent start tunnel error: {e}")

    def _on_show_qr(self, icon, item):
        def _start_and_show():
            folder = self.config.get("upload_folder")
            port = self.config.get("port", 8787)
            
            self.server.start(folder, port)
            
            try:
                # This might block up to 15 seconds
                url = self.tunnel.start(port)
                self.config["is_collecting"] = True
                save_config(self.config)
                
                # Update icon since state changed
                icon.icon = self.active_image
                self._update_menu()
                
                import sys
                import subprocess
                if self.qr_proc and self.qr_proc.poll() is None:
                    self.qr_proc.terminate()
                self.qr_proc = subprocess.Popen([sys.executable, "--qr-window", url], creationflags=subprocess.CREATE_NO_WINDOW)
                
            except Exception as e:
                notify_error(f"터널 연결 실패: {e}")
                self.config["is_collecting"] = False
                save_config(self.config)
                self._update_menu()
                
        threading.Thread(target=_start_and_show, daemon=True).start()

    def _on_stop_collection(self, icon, item):
        self.server.stop()
        self.tunnel.stop()
        self.config["is_collecting"] = False
        save_config(self.config)
        
        if self.qr_proc and self.qr_proc.poll() is None:
            self.qr_proc.terminate()
             
        self._update_menu()

    def _on_toggle_autostart(self, icon, item):
        if startup.is_enabled():
            startup.disable()
            self.config["autostart"] = False
        else:
            startup.enable()
            self.config["autostart"] = True
        save_config(self.config)
        self._update_menu()

    def _on_quit(self, icon, item):
        self.server.stop()
        self.tunnel.stop()
        icon.stop()
