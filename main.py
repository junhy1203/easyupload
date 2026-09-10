import sys
import os
import ctypes
import msvcrt

def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == '--folder-picker':
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            folder = filedialog.askdirectory(title="저장할 폴더를 선택하세요")
            root.destroy()
            if folder:
                print(folder)
            sys.exit(0)
            
        elif sys.argv[1] == '--qr-window':
            if len(sys.argv) > 2:
                url = sys.argv[2]
                from qr_window import QRWindow
                window = QRWindow()
                window._create_window(url)
            sys.exit(0)

    from tray import TrayApp
    from notifier import notify_error
    check_single_instance()
    
    try:
        app = TrayApp()
        app.run()
    except Exception as e:
        notify_error(f"예기치 않은 오류가 발생했습니다:\n{e}")

def check_single_instance():
    lock_file_path = os.path.join(os.environ.get("TEMP", "C:\\temp"), "eboard_receiver.lock")
    try:
        fd = os.open(lock_file_path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    except OSError:
        ctypes.windll.user32.MessageBoxW(0, "프로그램이 이미 실행 중입니다. 시스템 트레이를 확인하세요.", "전자칠판 파일 수신기", 0x10)
        sys.exit(0)

if __name__ == "__main__":
    main()
