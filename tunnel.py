import subprocess
import threading
import re
import os
import sys

class CloudflareTunnel:
    def __init__(self):
        self.process = None
        self.url = None
        self.thread = None

    def _get_cloudflared_path(self):
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        original_cf = os.path.join(base_path, "assets", "cloudflared.exe")
        
        # PyInstaller _MEI 폴더 잠금 버그 방지를 위해 Temp 폴더로 복사하여 실행
        temp_dir = os.path.join(os.environ.get("TEMP", "C:\\temp"), "EBoardReceiverCache")
        os.makedirs(temp_dir, exist_ok=True)
        cached_cf = os.path.join(temp_dir, "cloudflared.exe")
        
        if not os.path.exists(cached_cf) or (os.path.exists(original_cf) and os.path.getsize(original_cf) != os.path.getsize(cached_cf)):
            import shutil
            try:
                shutil.copy2(original_cf, cached_cf)
            except Exception as e:
                print(f"Copy error: {e}")
                return original_cf
                
        return cached_cf

    def start(self, port: int) -> str:
        if self.process is not None:
            return self.url

        cf_path = self._get_cloudflared_path()
        if not os.path.exists(cf_path):
            raise FileNotFoundError("cloudflared.exe not found in assets.")

        # Run cloudflared and capture stderr (where it prints logs)
        self.process = subprocess.Popen(
            [cf_path, "tunnel", "--url", f"http://localhost:{port}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
            text=True
        )

        url_pattern = re.compile(r"(https://[a-zA-Z0-9-]+\.trycloudflare\.com)")
        
        # Wait up to 15 seconds to find the URL
        import time
        start_time = time.time()
        
        while time.time() - start_time < 15:
            line = self.process.stderr.readline()
            if not line and self.process.poll() is not None:
                break
            match = url_pattern.search(line)
            if match:
                url_candidate = match.group(1)
                # 시스템 통신용 URL은 무시하고 실제 터널 URL만 캡처
                if "api.trycloudflare.com" in url_candidate or "update.trycloudflare.com" in url_candidate:
                    continue
                
                self.url = url_candidate
                
                # Start a background thread to consume remaining output to prevent blocking
                self.thread = threading.Thread(target=self._consume_output, daemon=True)
                self.thread.start()
                
                return self.url

        self.stop()
        raise TimeoutError("Failed to obtain Cloudflare Tunnel URL within 15 seconds.")

    def _consume_output(self):
        while self.process and self.process.poll() is None:
            self.process.stderr.readline()
            self.process.stdout.readline()

    def stop(self):
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                pass
            
            try:
                self.process.kill()
                self.process.wait(timeout=1)
            except Exception:
                pass
            
            if self.process.stdout:
                self.process.stdout.close()
            if self.process.stderr:
                self.process.stderr.close()
                
            self.process = None
            self.url = None

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None
