import os
import sys
import shutil
import winreg
import tkinter as tk
import tkinter.ttk as ttk
from tkinter import messagebox
import threading
import subprocess
import tempfile
import time

APP_NAME = "EBoardReceiver"
INSTALL_DIR = r"C:\EBoardReceiver"
EXE_NAME = "eboard-receiver.exe"

def run_installer(progress_var, status_var, root):
    staged_path = None
    try:
        # 1. Create directory
        status_var.set(f"{INSTALL_DIR} 폴더 생성 중...")
        if not os.path.exists(INSTALL_DIR):
            os.makedirs(INSTALL_DIR)
        progress_var.set(20)
        time.sleep(0.5)
        
        # 2. Extract eboard-receiver.exe
        status_var.set("파일 복사 중...")
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
            
        src_exe = os.path.join(base_path, "assets", EXE_NAME)
        dest_exe = os.path.join(INSTALL_DIR, EXE_NAME)
        
        if not os.path.isfile(src_exe):
            raise FileNotFoundError("설치할 원본 실행 파일을 찾을 수 없습니다.")
        with tempfile.NamedTemporaryFile(dir=INSTALL_DIR, suffix=".exe", delete=False) as staged:
            staged_path = staged.name
        shutil.copy2(src_exe, staged_path)
        subprocess.run(
            ["taskkill", "/F", "/T", "/IM", EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        os.replace(staged_path, dest_exe)
        staged_path = None
        progress_var.set(60)
        time.sleep(0.5)
        
        # 3. Add to startup
        status_var.set("시작프로그램 자동 실행 등록 중...")
        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        command = subprocess.list2cmdline([dest_exe])
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        # Remove registrations made by older installers when upgrading the same path.
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, run_key, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                previous, _ = winreg.QueryValueEx(key, APP_NAME)
                if os.path.normcase(previous.strip('"')) == os.path.normcase(dest_exe):
                    winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        progress_var.set(80)
        time.sleep(0.5)
        
        # 4. Start the app
        status_var.set("프로그램 실행 중...")
        subprocess.Popen([dest_exe], creationflags=subprocess.CREATE_NO_WINDOW)
        progress_var.set(100)
        time.sleep(0.5)
        
        messagebox.showinfo("설치 완료", "설치가 성공적으로 완료되었습니다!\n우측 하단 트레이 아이콘을 확인해주세요.")
        root.after(0, root.destroy)
        
    except Exception as e:
        messagebox.showerror("설치 오류", f"설치 중 오류가 발생했습니다:\n{e}")
        root.after(0, root.destroy)
    finally:
        if staged_path is not None:
            try:
                os.unlink(staged_path)
            except OSError:
                pass

def main():
    root = tk.Tk()
    root.title("전자칠판 파일 수신기 설치")
    root.geometry("400x150")
    root.resizable(False, False)
    
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - 200
    y = (root.winfo_screenheight() // 2) - 75
    root.geometry(f"400x150+{x}+{y}")
    
    tk.Label(root, text="전자칠판 QR 파일 수신기 설치", font=("Malgun Gothic", 14, "bold")).pack(pady=10)
    
    status_var = tk.StringVar(value="설치 준비 중...")
    tk.Label(root, textvariable=status_var, font=("Malgun Gothic", 10)).pack()
    
    progress_var = tk.IntVar(value=0)
    pb = ttk.Progressbar(root, variable=progress_var, maximum=100, length=300)
    pb.pack(pady=15)
    
    threading.Thread(target=run_installer, args=(progress_var, status_var, root), daemon=True).start()
    
    root.mainloop()

if __name__ == "__main__":
    main()
