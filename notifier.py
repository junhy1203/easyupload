from winotify import Notification, audio
import os

def notify_file_received(filename: str, folder_name: str):
    try:
        toast = Notification(app_id="전자칠판 QR 파일 수신기",
                             title="📥 파일 수신 완료",
                             msg=f"{filename} → {folder_name}",
                             duration="short")
        toast.set_audio(audio.Default, loop=False)
        toast.show()
    except Exception as e:
        print(f"Error showing notification: {e}")

def notify_error(msg: str):
    try:
        toast = Notification(app_id="전자칠판 QR 파일 수신기",
                             title="⚠️ 오류 발생",
                             msg=msg,
                             duration="long")
        toast.set_audio(audio.Mail, loop=False)
        toast.show()
    except Exception as e:
        print(f"Error showing error notification: {e}")
