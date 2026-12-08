"""Explicit capture and crop of local detection templates."""
from contextlib import ExitStack
from datetime import datetime
import os
import time
from uuid import uuid4
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk, messagebox

import cv2
import numpy as np
from PIL import Image, ImageTk

from app_storage import data_dir
from desktop_capture import DesktopCapture
from detector import STATE_ROIS, valid_state_template, validate_frame

REPLAY_FPS = 10
REPLAY_SECONDS = 120

LABELS = {
    "Minigame": "mini",
    "Bite": "bite",
    "Catch confirmed": "success",
    "Waiting for bite": "wait",
    "Fish escaped": "failure",
    "Waiting / cancel prompt": "wait_cancel",
}

def game_target(title):
    from main import U, region, window_title
    handle = U.GetForegroundWindow()
    name = window_title(handle).casefold() if handle else ""
    if not title or title.casefold() not in name or "fishingauto" in name or U.IsIconic(handle):
        raise RuntimeError("Switch to the configured game window before the capture.")
    rect = region(handle)
    width, height = rect["width"], rect["height"]
    if width < 640 or height < 360 or abs(width / height - 16 / 9) > .09:
        raise ValueError("Use a 16:9 game window, at least 640 × 360.")
    return handle, rect

def game_frame(capture, handle, rect):
    from main import U, region
    if U.GetForegroundWindow() != handle or U.IsIconic(handle) or region(handle) != rect:
        raise RuntimeError("The game window changed during capture.")
    frame = validate_frame(capture.grab(rect), 4, "TEMPLATE_CAPTURE")
    if U.GetForegroundWindow() != handle or U.IsIconic(handle) or region(handle) != rect:
        raise RuntimeError("The game window changed during capture.")
    if frame.shape[:2] != (1080, 1920):
        frame = cv2.resize(frame, (1920, 1080))
    return frame

def capture_game(title):
    handle, rect = game_target(title)
    with DesktopCapture() as capture:
        return cv2.cvtColor(game_frame(capture, handle, rect), cv2.COLOR_BGRA2RGB)

def open_replay_writer(path):
    writer = cv2.VideoWriter(
        str(path), cv2.CAP_OPENCV_MJPEG, cv2.VideoWriter_fourcc(*"MJPG"),
        REPLAY_FPS, (1920, 1080),
    )
    if not writer.isOpened():
        writer.release()
        raise OSError("Could not create the trial fishing video.")
    return writer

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
    screen_width, screen_height = dialog.winfo_screenwidth(), dialog.winfo_screenheight()
    dialog.geometry(f"{min(1120, round(screen_width * .85))}x{min(850, round(screen_height * .85))}")
    dialog.minsize(min(520, screen_width), min(460, screen_height))
    body = ttk.Frame(dialog, padding=12)
    body.pack(fill="both", expand=True)
    selection = tk.StringVar(value=next(iter(LABELS)))
    picker = ttk.Combobox(body, textvariable=selection, values=tuple(LABELS), state="readonly", width=26)
    picker.pack(fill="x")
    status = tk.StringVar(value=local("Stop fishing, choose a state, then switch to the game after clicking Capture.", "หยุดตกปลา เลือกสถานะ แล้วสลับเข้าเกมภายใน 3 วินาทีหลังจากกดแคป"))
    ttk.Label(body, textvariable=status, wraplength=365).pack(fill="x", pady=6)
    canvas = tk.Canvas(body, width=360, height=100, highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    directory = data_dir() / "templates"
    frame_image = None
    start = None
    box = None
    view = None
    zoom = tk.BooleanVar(value=False)
    replay = None
    recording = None
    scheduled = None
    recording_path = None
    frame_count = 0

    def reset_selection():
        nonlocal start, box
        start = box = None
        save.state(["disabled"])
        path = directory / (LABELS[selection.get()] + ".png")
        restore.state(["!disabled"] if path.is_file() else ["disabled"])

    def reset_preview():
        nonlocal frame_image, view
        frame_image = view = None
        reset_selection()
        canvas.delete("all")

    def redraw(*_):
        nonlocal view
        canvas.delete("all")
        if frame_image is None:
            return
        x, y, width, height = STATE_ROIS[LABELS[selection.get()]]
        left, top, right, bottom = (x,y,x+width,y+height) if zoom.get() else (0,0,*frame_image.size)
        ratio = min(canvas.winfo_width() / (right-left), canvas.winfo_height() / (bottom-top))
        display_width = max(1, round((right-left) * ratio))
        display_height = max(1, round((bottom-top) * ratio))
        offset_x = (canvas.winfo_width() - display_width) // 2
        offset_y = (canvas.winfo_height() - display_height) // 2
        view = left, top, offset_x, offset_y, display_width / (right-left), display_height / (bottom-top)

        image = frame_image.crop((left,top,right,bottom))
        sampler = Image.Resampling.NEAREST if zoom.get() else Image.Resampling.LANCZOS
        canvas.image = ImageTk.PhotoImage(image.resize((display_width,display_height),sampler))
        canvas.create_image(offset_x,offset_y,image=canvas.image,anchor="nw")
        canvas.create_rectangle(*screen_point(x,y),*screen_point(x+width,y+height),outline="#facc15",width=2)
        if box is not None:
            canvas.create_rectangle(*screen_point(*box[:2]),*screen_point(*box[2:]),outline="#57d9ef",width=2,tags="selection")

    def screen_point(x,y):
        left,top,offset_x,offset_y,scale_x,scale_y = view
        return offset_x+(x-left)*scale_x, offset_y+(y-top)*scale_y

    def show_frame(frame):
        nonlocal frame_image
        frame_image = Image.fromarray(frame)
        update_state_preview()

    def update_state_preview(*_):
        reset_selection()
        redraw()
        if frame_image is not None:
            status.set(local("Select the icon or text inside the yellow box. Zoom in for a precise crop.", "ลากเลือกไอคอนหรือข้อความในกรอบเหลือง ใช้โหมดขยายเพื่อเลือกให้แม่นยำ"))

    def preview():
        nonlocal scheduled
        scheduled = None
        try:
            if app.worker and app.worker.is_alive():
                raise RuntimeError("Stop fishing before capturing a template.")
            show_frame(capture_game(app.vars["window"].get().strip()))
        except (ValueError, RuntimeError, OSError, cv2.error) as exc:
            status.set(str(exc))
        finally:
            dialog.deiconify()
            dialog.lift()

    def schedule_capture():
        nonlocal scheduled
        reset_preview()
        dialog.withdraw()
        scheduled = dialog.after(3000, preview)

    def show_replay_frame(*_):
        if replay is None:
            reset_preview()
            return
        index = int(timeline.get())
        replay.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = replay.read()
        if ok:
            show_frame(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frame_label.set(f"{index / REPLAY_FPS:.1f}s · {index + 1}/{int(replay.get(cv2.CAP_PROP_FRAME_COUNT))}")
        else:
            reset_preview()
            status.set(local("Could not read that frame.", "อ่านเฟรมนี้ไม่ได้"))

    def finish_recording(error=None, closing=False):
        nonlocal recording, replay
        if recording is not None:
            recording.close()
            recording = None
        app.template_recording = False
        if recording_path is not None and frame_count == 0:
            recording_path.unlink(missing_ok=True)
        if closing:
            return
        dialog.deiconify()
        dialog.lift()
        if frame_count:
            if replay is not None:
                replay.release()
            replay = cv2.VideoCapture(str(recording_path), cv2.CAP_OPENCV_MJPEG)
            if replay.isOpened():
                count = int(replay.get(cv2.CAP_PROP_FRAME_COUNT))
                timeline.configure(to=max(0,count - 1),state="normal")
                timeline.set(0)
                show_replay_frame()
                clip_label.set(str(recording_path))
            else:
                replay.release()
                replay = None
                timeline.configure(state="disabled")
                status.set(local("Video saved. Preview could not open.", "บันทึกคลิปแล้ว แต่เปิดตัวอย่างไม่ได้"))
        if error:
            status.set(str(error))

    def record_tick(capture, writer, handle, rect, deadline):
        nonlocal frame_count, scheduled
        from main import U
        scheduled = None
        if time.monotonic() >= deadline or U.GetAsyncKeyState(0x78) & 0x8000 or U.GetForegroundWindow() != handle:
            finish_recording()
            return
        started = time.monotonic()
        try:
            frame = game_frame(capture, handle, rect)
            writer.write(cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR))
            frame_count += 1
        except (RuntimeError, OSError, ValueError, cv2.error) as exc:
            finish_recording(exc)
            return
        delay = max(1, round((1 / REPLAY_FPS - (time.monotonic() - started)) * 1000))
        scheduled = dialog.after(delay, record_tick, capture, writer, handle, rect, deadline)

    def start_recording():
        nonlocal recording, recording_path, frame_count, scheduled
        scheduled = None
        recording_path = None
        frame_count = 0
        try:
            handle, rect = game_target(app.vars["window"].get().strip())
            folder = data_dir() / "recordings"
            folder.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            recording_path = folder / f"trial-{stamp}-{uuid4().hex[:8]}.avi"
            recording = ExitStack()
            capture = recording.enter_context(DesktopCapture())
            writer = open_replay_writer(recording_path)
            recording.callback(writer.release)
        except (RuntimeError, OSError, ValueError, cv2.error) as exc:
            finish_recording(exc)
            return
        record_tick(capture, writer, handle, rect, time.monotonic() + REPLAY_SECONDS)

    def schedule_recording():
        nonlocal scheduled
        if app.worker and app.worker.is_alive():
            status.set(local("Stop automatic fishing first.", "หยุดตกปลาอัตโนมัติก่อน"))
            return
        reset_preview()
        app.template_recording = True
        dialog.withdraw()
        scheduled = dialog.after(3000, start_recording)

    def close_capture(event):
        if event.widget is not dialog:
            return
        if scheduled is not None:
            dialog.after_cancel(scheduled)
        if app.template_recording:
            finish_recording(closing=True)
        if replay is not None:
            replay.release()

    def point(event):
        left,top,offset_x,offset_y,scale_x,scale_y = view
        x,y,w,h = STATE_ROIS[LABELS[selection.get()]]
        px = round(left + (event.x-offset_x)/scale_x)
        py = round(top + (event.y-offset_y)/scale_y)
        return max(x,min(px,x+w)), max(y,min(py,y+h))

    def begin_selection(event):
        nonlocal start, box
        if view is None:
            return
        position = point(event)
        cursor = screen_point(*position)
        if max(abs(cursor[0]-event.x),abs(cursor[1]-event.y)) > 2:
            return
        start = position
        box = (*start,*start)
        canvas.delete("selection")
        canvas.create_rectangle(*cursor,*cursor,outline="#57d9ef",width=2,tags="selection")
        save.state(["disabled"])

    def drag(event):
        nonlocal box
        if start is not None:
            end = point(event)
            box = (*start,*end)
            canvas.coords("selection", *screen_point(*start), *screen_point(*end))

    def finish_selection(event):
        nonlocal start
        drag(event)
        start = None
        if box and abs(box[0] - box[2]) >= 8 and abs(box[1] - box[3]) >= 8:
            save.state(["!disabled"])

    def save_selected():
        x1, x2 = sorted((box[0], box[2]))
        y1, y2 = sorted((box[1], box[3]))
        name = LABELS[selection.get()]
        try:
            selected = np.asarray(frame_image.crop((x1,y1,x2,y2)))
            pixels = cv2.cvtColor(selected, cv2.COLOR_RGB2GRAY)
            save_template(directory / (name + ".png"), name, pixels)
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
    ttk.Button(body,text=local("Trial fishing in 3 seconds", "ทดลองตกใน 3 วินาที"),command=schedule_recording).pack(fill="x",pady=(8,2))
    ttk.Label(body,text=local("Switch to the game, fish by hand, then hold F9 or leave the game window. Maximum 2 minutes.", "สลับเข้าเกม ตกด้วยมือ แล้วกด F9 ค้างหรือสลับออกจากเกมเพื่อหยุดอัด (สูงสุด 2 นาที)"),wraplength=365).pack(fill="x")
    frame_label = tk.StringVar()
    clip_label = tk.StringVar()
    timeline = tk.Scale(body,from_=0,to=0,orient="horizontal",showvalue=False,state="disabled",command=show_replay_frame)
    timeline.pack(fill="x")
    ttk.Label(body,textvariable=frame_label).pack(anchor="w")
    ttk.Label(body,textvariable=clip_label,wraplength=365).pack(anchor="w")
    app.template_recording = False
    dialog.bind("<Destroy>", close_capture,add="+")
    ttk.Checkbutton(buttons,text=local("Zoom selection area", "ขยายพื้นที่เลือก"),variable=zoom,command=redraw).pack(side="left",padx=5)
    picker.bind("<<ComboboxSelected>>", update_state_preview)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", begin_selection)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", finish_selection)
    reset_preview()
