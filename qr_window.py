import tkinter as tk

import qrcode
from PIL import ImageTk


def show_qr(url: str):
    background = "#F4F5F7"
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=background)

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=7, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    photo = ImageTk.PhotoImage(qr.make_image(fill_color="black", back_color="white").get_image())
    tk.Label(root, image=photo, bg="white", borderwidth=0).pack(padx=24, pady=(24, 16))

    close_button = tk.Button(
        root,
        text="종료",
        command=root.destroy,
        font=("Segoe UI", 11),
        bg="#20252D",
        fg="white",
        activebackground="#353C47",
        activeforeground="white",
        cursor="hand2",
        relief="flat",
        borderwidth=0,
        padx=36,
        pady=9,
    )
    close_button.pack(pady=(0, 24))
    root.bind("<Escape>", lambda _event: root.destroy())

    root.update_idletasks()
    width = root.winfo_reqwidth()
    height = root.winfo_reqheight()
    x = (root.winfo_screenwidth() - width) // 2
    y = (root.winfo_screenheight() - height) // 2
    root.geometry(f"{width}x{height}+{x}+{y}")
    root.deiconify()
    close_button.focus_force()
    root.mainloop()
