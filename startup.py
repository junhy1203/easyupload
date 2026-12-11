import os
import subprocess
import winreg
import sys

APP_NAME = "EBoardReceiver"

def app_command() -> list[str]:
    if getattr(sys, 'frozen', False):
        return [sys.executable]
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")]

def enable():
    command = subprocess.list2cmdline(app_command())
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        winreg.CloseKey(key)
    except Exception as e:
        print(f"Error enabling autostart: {e}")

def disable():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, APP_NAME)
        winreg.CloseKey(key)
    except FileNotFoundError:
        pass # Already disabled
    except Exception as e:
        print(f"Error disabling autostart: {e}")

def is_enabled() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return value == subprocess.list2cmdline(app_command())
    except FileNotFoundError:
        return False
    except Exception:
        return False
