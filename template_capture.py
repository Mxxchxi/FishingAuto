"""Explicit capture and crop of local detection templates."""
import os
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk, messagebox

import cv2
from PIL import Image, ImageTk

from app_storage import data_dir
from desktop_capture import DesktopCapture
from detector import STATE_ROIS, valid_state_template, validate_frame

LABELS = {
    "Minigame": "mini",
    "Bite": "bite",
    "Catch confirmed": "success",
    "Waiting for bite": "wait",
    "Fish escaped": "failure",
    "Waiting / cancel prompt": "wait_cancel",
}

def capture_game(title):
    from main import U, region, window_title
    handle = U.GetForegroundWindow()
    name = window_title(handle).casefold() if handle else ""
    if not title or title.casefold() not in name or "fishingauto" in name or U.IsIconic(handle):
        raise RuntimeError("Switch to the configured game window before the capture.")
    rect = region(handle)
    width, height = rect["width"], rect["height"]
    if width < 640 or height < 360 or abs(width / height - 16 / 9) > .09:
        raise ValueError("Use a 16:9 game window, at least 640 × 360.")
    with DesktopCapture() as capture:
        frame = validate_frame(capture.grab(rect), 4, "TEMPLATE_CAPTURE")
    if U.GetForegroundWindow() != handle or U.IsIconic(handle) or region(handle) != rect:
        raise RuntimeError("The game window changed during capture. Try again.")
    if frame.shape[:2] != (1080, 1920):
        frame = cv2.resize(frame, (1920, 1080))
    return cv2.cvtColor(frame, cv2.COLOR_BGRA2GRAY)

def save_template(path, name, pixels):
    if not valid_state_template(name, pixels):
        raise ValueError("Select a clear, distinctive area at least 8 × 8 pixels.")
    ok, encoded = cv2.imencode(".png", pixels)
    if not ok:
        raise OSError("Could not encode the template image.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = file.name
            file.write(encoded.tobytes())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)

def open_template_capture(app):
    current = getattr(app, "template_dialog", None)
    if current is not None and current.winfo_exists():
        current.lift()
        return
    dialog = tk.Toplevel(app.root)
    app.template_dialog = dialog
    thai = app.appearance.language == "TH"
    def local(en, th):
        return th if thai else en
    dialog.title(local("Personal detection templates", "ภาพต้นแบบส่วนตัว"))
    body = ttk.Frame(dialog, padding=12)
    body.pack(fill="both", expand=True)
    selection = tk.StringVar(value=next(iter(LABELS)))
    picker = ttk.Combobox(body, textvariable=selection, values=tuple(LABELS), state="readonly", width=26)
    picker.pack(fill="x")
    status = tk.StringVar(value=local("Stop fishing, choose a state, then switch to the game after clicking Capture.", "หยุดตกปลา เลือกสถานะ แล้วสลับเข้าเกมภายใน 3 วินาทีหลังจากกดแคป"))
    ttk.Label(body, textvariable=status, wraplength=365).pack(fill="x", pady=6)
    canvas = tk.Canvas(body, width=360, height=100, highlightthickness=0)
    canvas.pack()
    directory = data_dir() / "templates"
    crop = None
    start = None
    box = None
    scale = 1

    def reset_preview(*_):
        nonlocal crop, start, box
        crop = start = box = None
        canvas.delete("all")
        save.state(["disabled"])
        path = directory / (LABELS[selection.get()] + ".png")
        restore.state(["!disabled"] if path.is_file() else ["disabled"])

    def preview():
        nonlocal crop, scale
        try:
            if app.worker and app.worker.is_alive():
                raise RuntimeError("Stop fishing before capturing a template.")
            frame = capture_game(app.vars["window"].get().strip())
            x, y, width, height = STATE_ROIS[LABELS[selection.get()]]
            crop = frame[y:y + height, x:x + width]
            scale = 2 if width * 2 + 40 < dialog.winfo_screenwidth() else 1
            image = Image.fromarray(crop)
            canvas.image = ImageTk.PhotoImage(image.resize((width * scale, height * scale), Image.Resampling.NEAREST))
            canvas.configure(width=width * scale, height=height * scale)
            canvas.create_image(0, 0, image=canvas.image, anchor="nw")
            status.set(local("Drag around the text or icon you want the detector to match.", "ลากกรอบรอบข้อความหรือไอคอนที่ต้องการใช้ตรวจจับ"))
        except (ValueError, RuntimeError, OSError, cv2.error) as exc:
            status.set(str(exc))
        finally:
            dialog.deiconify()
            dialog.lift()

    def schedule_capture():
        reset_preview()
        dialog.withdraw()
        dialog.after(3000, preview)

    def point(event):
        height, width = crop.shape
        return max(0,min(event.x,width * scale)), max(0,min(event.y,height * scale))

    def begin_selection(event):
        nonlocal start, box
        if crop is None:
            return
        start = point(event)
        box = (*start, *start)
        canvas.delete("selection")
        canvas.create_rectangle(*box, outline="#57d9ef", width=2, tags="selection")
        save.state(["disabled"])

    def drag(event):
        nonlocal box
        if start is not None:
            box = (*start, *point(event))
            canvas.coords("selection", *box)

    def finish_selection(event):
        drag(event)
        if box and abs(box[0] - box[2]) >= 8 * scale and abs(box[1] - box[3]) >= 8 * scale:
            save.state(["!disabled"])

    def save_selected():
        x1, x2 = sorted((box[0] // scale, box[2] // scale))
        y1, y2 = sorted((box[1] // scale, box[3] // scale))
        name = LABELS[selection.get()]
        try:
            save_template(directory / (name + ".png"), name, crop[y1:y2, x1:x2])
        except (ValueError, OSError, cv2.error) as exc:
            status.set(str(exc))
            return
        restore.state(["!disabled"])
        status.set(local("Saved on this computer. Applies on the next fishing start.", "บันทึกในเครื่องแล้ว มีผลเมื่อเริ่มตกปลาครั้งถัดไป"))

    def restore_selected():
        if not messagebox.askyesno("Restore built-in image", "Remove the personal template for this state?", parent=dialog):
            return
        try:
            (directory / (LABELS[selection.get()] + ".png")).unlink(missing_ok=True)
        except OSError as exc:
            status.set(str(exc))
            return
        restore.state(["disabled"])
        status.set("Built-in template restored for the next fishing start.")

    buttons = ttk.Frame(body)
    buttons.pack(fill="x", pady=(8, 0))
    ttk.Button(buttons, text=local("Capture in 3 seconds", "แคปใน 3 วินาที"), command=schedule_capture).pack(side="left")
    save = ttk.Button(buttons, text=local("Save crop", "บันทึกต้นแบบ"), command=save_selected)
    save.pack(side="left", padx=4)
    restore = ttk.Button(buttons, text=local("Restore built-in", "คืนภาพเดิม"), command=restore_selected)
    restore.pack(side="left")
    picker.bind("<<ComboboxSelected>>", reset_preview)
    canvas.bind("<Button-1>", begin_selection)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", finish_selection)
    reset_preview()
