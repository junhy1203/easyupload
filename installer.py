import os
import sys
import shutil
import winreg
import tkinter as tk
import tkinter.ttk as ttk
from tkinter import messagebox
import threading
import subprocess
import time

APP_NAME = "EBoardReceiver"
INSTALL_DIR = r"C:\EBoardReceiver"
EXE_NAME = "eboard-receiver.exe"

def run_installer(progress_var, status_var, root):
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
        
        # If already running, kill it
        subprocess.run(["taskkill", "/F", "/IM", EXE_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)
        
        if os.path.exists(src_exe):
            shutil.copy2(src_exe, dest_exe)
        else:
            raise FileNotFoundError("설치할 원본 실행 파일을 찾을 수 없습니다.")
        progress_var.set(60)
        time.sleep(0.5)
        
        # 3. Add to startup
        status_var.set("시작프로그램 자동 실행 등록 중...")
        # Since the installer runs as Admin, register to HKEY_LOCAL_MACHINE to run for all users on this PC
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, dest_exe)
            winreg.CloseKey(key)
        except Exception as e:
            print(f"HKLM 등록 실패, HKCU로 시도합니다: {e}")
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, dest_exe)
            winreg.CloseKey(key)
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
