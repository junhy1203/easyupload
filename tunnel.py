import subprocess
import threading
import re
import random
import http.client
import os
import sys
import time
from concurrent.futures import Future
from dataclasses import dataclass
from urllib.parse import urlsplit


URL_PATTERN = re.compile(r"\|\s+(https://[a-z0-9-]+\.trycloudflare\.com)\s+\|", re.I)
START_TIMEOUT = 45
PUBLIC_READY_TIMEOUT = 20
RATE_LIMIT_DELAYS = (10, 20)
RATE_LIMIT_PATTERN = re.compile(r"quick tunnel provisioning failed with status 429\b", re.I)
STOPPED = "Cloudflare 연결을 중지했습니다."


class TunnelRateLimited(RuntimeError):
    pass


@dataclass
class _TunnelAttempt:
    process: subprocess.Popen
    ready: Future
    last_error: str = ""


class CloudflareTunnel:
    def __init__(self, *, ready_marker=None):
        self._ready_marker = ready_marker
        self._lock = threading.Lock()
        self._attempt = None
        self._stopped = threading.Event()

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

    def start(self, port: int, *, cancel=None) -> str:
        with self._lock:
            stopped = self._stopped
        for delay in (*RATE_LIMIT_DELAYS, None):
            try:
                return self._start_once(port, stopped=stopped, cancel=cancel)
            except TunnelRateLimited:
                if delay is None:
                    raise
                if stopped.wait(delay + random.uniform(0, 2)):
                    raise RuntimeError(STOPPED) from None

    def _start_once(self, port: int, *, stopped, cancel) -> str:
        with self._lock:
            if stopped.is_set() or (cancel is not None and cancel.is_set()):
                raise RuntimeError(STOPPED)
            attempt = self._attempt
            if attempt is None or attempt.process.poll() is not None:
                cf_path = self._get_cloudflared_path()
                if not os.path.isfile(cf_path):
                    raise FileNotFoundError("cloudflared.exe를 찾을 수 없습니다.")
                process = subprocess.Popen(
                    [cf_path, "tunnel", "--no-autoupdate", "--protocol", "auto",
                     "--url", f"http://127.0.0.1:{port}"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    encoding="utf-8",
                    errors="replace",
                )
                attempt = self._attempt = _TunnelAttempt(process, Future())
                threading.Thread(target=self._read_output, args=(attempt,), daemon=True).start()

        try:
            url = attempt.ready.result(timeout=START_TIMEOUT)
        except TimeoutError:
            with self._lock:
                if attempt.ready.done():
                    url = attempt.ready.result()
                else:
                    detail = f"\n{attempt.last_error}" if attempt.last_error else ""
                    error = TimeoutError(f"Cloudflare에 {START_TIMEOUT}초 안에 연결하지 못했습니다.{detail}")
                    if self._attempt is attempt:
                        self._stop_locked(error)
                    raise error

        if self._ready_marker:
            try:
                self._wait_for_public_url(url, stopped, cancel)
            except RuntimeError as error:
                with self._lock:
                    if self._attempt is attempt:
                        self._stop_locked(error)
                raise
        return url

    def _wait_for_public_url(self, url, stopped, cancel):
        address = urlsplit(url)
        marker = self._ready_marker.encode("ascii")
        deadline = time.monotonic() + PUBLIC_READY_TIMEOUT
        while not stopped.is_set() and not (cancel is not None and cancel.is_set()):
            connection = http.client.HTTPSConnection(address.hostname, timeout=2)
            try:
                connection.request("GET", "/_eboard/ready", headers={"Cache-Control": "no-cache"})
                response = connection.getresponse()
                if response.status == 200 and response.read(len(marker) + 1) == marker:
                    return
            except (OSError, http.client.HTTPException):
                pass
            finally:
                connection.close()
            if stopped.wait(1):
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("공개 주소에서 이 PC의 업로드 서버에 연결하지 못했습니다.")
        raise RuntimeError(STOPPED)

    def _read_output(self, attempt):
        url = None
        connected = False
        rate_limited = False
        with attempt.process.stdout as output:
            for line in output:
                if attempt.ready.done():
                    continue
                match = URL_PATTERN.search(line)
                if match:
                    url = match.group(1)
                if "Registered tunnel connection" in line:
                    connected = True
                rate_limited |= bool(RATE_LIMIT_PATTERN.search(line))
                with self._lock:
                    if attempt.ready.done():
                        continue
                    if " ERR " in line or "failed" in line.lower():
                        attempt.last_error = line.strip()[:300]
                    if url and connected:
                        attempt.ready.set_result(url)

        exit_code = attempt.process.wait()
        with self._lock:
            if not attempt.ready.done():
                detail = attempt.last_error
                if rate_limited:
                    attempt.ready.set_exception(TunnelRateLimited(
                        "Cloudflare가 공개 QR 발급을 잠시 제한했습니다. (HTTP 429)"
                    ))
                    return
                if "lookup api.trycloudflare.com" in detail.lower():
                    detail = "DNS에서 api.trycloudflare.com 주소를 찾을 수 없습니다. 네트워크 DNS 설정을 확인하세요."
                if not detail:
                    detail = f"cloudflared가 연결 전에 종료되었습니다. (종료 코드 {exit_code})"
                attempt.ready.set_exception(RuntimeError(detail))

    def _stop_locked(self, error):
        attempt = self._attempt
        self._attempt = None
        if attempt is None:
            return
        if not attempt.ready.done():
            attempt.ready.set_exception(error)
        if attempt.process.poll() is None:
            attempt.process.terminate()
            try:
                attempt.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                attempt.process.kill()
                attempt.process.wait(timeout=1)

    def stop(self):
        with self._lock:
            self._stopped.set()
            self._stopped = threading.Event()
            self._stop_locked(RuntimeError(STOPPED))
