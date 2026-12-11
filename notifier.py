from winotify import Notification, audio
import threading
import time


_notification_lock = threading.Lock()
_last_file_notification = -float("inf")


def _toast_text(text):
    # winotify embeds the message in CDATA inside a PowerShell expandable string.
    text = " ".join(text.splitlines())
    return text.replace("`", "``").replace("$", "`$").replace("]]>", "]]]]><![CDATA[>")

def notify_file_received(filename: str, folder_name: str):
    global _last_file_notification
    with _notification_lock:
        now = time.monotonic()
        if now - _last_file_notification < 2:
            return
        _last_file_notification = now
    try:
        toast = Notification(app_id="전자칠판 QR 파일 수신기",
                             title="📥 파일 수신 완료",
                             msg=_toast_text(f"{filename} → {folder_name}"),
                             duration="short")
        toast.set_audio(audio.Default, loop=False)
        toast.show()
    except Exception as e:
        print(f"Error showing notification: {e}")

def notify_error(msg: str):
    try:
        toast = Notification(app_id="전자칠판 QR 파일 수신기",
                             title="⚠️ 오류 발생",
                             msg=_toast_text(msg),
                             duration="long")
        toast.set_audio(audio.Mail, loop=False)
        toast.show()
    except Exception as e:
        print(f"Error showing error notification: {e}")
