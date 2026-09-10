import tkinter as tk
import qrcode
from PIL import Image, ImageTk
import threading

class QRWindow:
    def __init__(self):
        self.root = None
        self.thread = None

    def show(self, url: str):
        if self.root is not None and self.root.winfo_exists():
            # If already open, just update and bring to front
            self._update_url(url)
            self.root.lift()
            self.root.attributes('-topmost', True)
            return

        self.thread = threading.Thread(target=self._create_window, args=(url,), daemon=True)
        self.thread.start()

    def _create_window(self, url: str):
        self.root = tk.Tk()
        self.root.title("📱 파일 업로드 QR")
        self.root.geometry("400x520")
        self.root.configure(bg="#1a1a2e")
        self.root.resizable(False, False)
        self.root.attributes('-topmost', True) # Always on top

        # QR Code Generation
        self.qr_label = tk.Label(self.root, bg="#1a1a2e")
        self.qr_label.pack(pady=30)
        
        self.url_var = tk.StringVar(value=url)
        
        self.url_label = tk.Label(self.root, textvariable=self.url_var, bg="#1a1a2e", fg="white", font=("Arial", 10), wraplength=350)
        self.url_label.pack(pady=10)

        btn_frame = tk.Frame(self.root, bg="#1a1a2e")
        btn_frame.pack(pady=20)

        copy_btn = tk.Button(btn_frame, text="🔗 주소 복사", command=self._copy_url, bg="#0f3460", fg="white", font=("Arial", 12), borderwidth=0, padx=15, pady=5)
        copy_btn.pack(side=tk.LEFT, padx=10)

        close_btn = tk.Button(btn_frame, text="✕ 닫기", command=self.root.destroy, bg="#e94560", fg="white", font=("Arial", 12), borderwidth=0, padx=15, pady=5)
        close_btn.pack(side=tk.LEFT, padx=10)

        self._update_url(url)
        
        # Center the window
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry('{}x{}+{}+{}'.format(width, height, x, y))

        self.root.mainloop()
        self.root = None

    def _update_url(self, url: str):
        if hasattr(self, 'url_var'):
            self.url_var.set(url)
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        img = img.resize((250, 250), Image.Resampling.LANCZOS)
        
        self.photo = ImageTk.PhotoImage(img)
        if hasattr(self, 'qr_label'):
            self.qr_label.config(image=self.photo)

    def _copy_url(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.url_var.get())
            self.root.update()
        except Exception as e:
            print(f"Error copying to clipboard: {e}")
