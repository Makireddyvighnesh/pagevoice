import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import win32gui
from capture import capture, chunks
import engine

TITLE = "Pagevoice  |  Local reader"
PREFS = Path(os.environ["LOCALAPPDATA"]) / "Pagevoice" / "settings.json"
voices = {**engine.VOICES, "Lessac  /  Fast US": "fast"}
events = queue.Queue()
audio = queue.Queue(2)
playing = threading.Event()
playing.set()
generation = 0
index = 0


def hotkeys():
    user = ctypes.windll.user32
    msg = wintypes.MSG()
    for key in "PK":
        if not user.RegisterHotKey(None, ord(key), 0x4003, ord(key)):
            events.put(("warning", key))
    while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x312:
            events.put(("shortcut", chr(msg.wParam)))


def produce():
    model = None
    fast = None
    current = -1
    while True:
        if current != generation:
            current, pos, voice, speed = request
        if pos >= len(lines) or audio.full():
            time.sleep(.05)
            continue
        try:
            if fast != (voice == "fast"):
                model = None
                fast = voice == "fast"
                model = engine.fast_engine() if fast else engine.load_engine()
            if current != generation:
                continue
            samples, rate = (engine.fast_speak(model, lines[pos], speed) if fast else
                             engine.speak(model, lines[pos], voice, speed))
            if current == generation:
                audio.put((current, pos, samples, rate))
            pos += 1
        except Exception as exc:
            events.put(("error", current, str(exc)))
            fast = None
            pos = len(lines)


def play():
    import sounddevice as sd
    while True:
        version, pos, samples, rate = audio.get()
        if version != generation:
            continue
        events.put(("position", version, pos))
        with sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency=.08) as stream:
            for start in range(0, len(samples), 960):
                while version == generation and not playing.wait(.04):
                    pass
                if version != generation:
                    stream.abort()
                    break
                stream.write(samples[start:start+960])
        if version == generation:
            events.put(("end", version, pos))


def guard(fn):
    try:
        fn()
    except Exception as exc:
        events.put(("fatal", str(exc)))


def restart(offset=0):
    global index, request, generation
    index = min(len(lines)-1, max(0, index+offset))
    request = (generation+1, index, voices[voice.get()], float(speed.get()))
    generation = request[0]
    display("Preparing")
    try:
        PREFS.parent.mkdir(exist_ok=True)
        PREFS.write_text(json.dumps([voice.get(), speed.get()]))
    except OSError:
        pass


def display(state):
    global status
    status = state
    heading.config(text=f"{state if playing.is_set() else 'Paused'}    /    {index+1} of {len(lines)}")
    passage.config(text=lines[index])
    progress["value"] = index+1


def toggle():
    if playing.is_set():
        playing.clear()
        pause.config(text="Resume")
    else:
        playing.set()
        pause.config(text="Pause")
    display(status)


def stop():
    root.destroy()
    os._exit(0)


def poll():
    global index
    while not events.empty():
        kind, *args = events.get()
        if kind == "shortcut":
            toggle() if args[0] == "P" else stop()
        elif kind == "warning":
            hint.config(text=f"Ctrl + Alt + {args[0]} unavailable. Use the buttons.")
        elif kind == "fatal":
            messagebox.showerror("Playback failed", args[0])
            stop()
        elif args[0] == generation:
            if kind == "error":
                display("Voice failed")
                messagebox.showerror("Try another voice", args[1])
            elif kind == "position":
                index = args[1]
                display("Reading")
            elif kind == "end":
                if args[1] == len(lines)-1:
                    stop()
                index = args[1]+1
                display("Preparing")
    root.after(60, poll)


def player():
    global root, heading, passage, progress, voice, speed, pause, hint
    root = tk.Tk()
    root.title(TITLE)
    root.protocol("WM_DELETE_WINDOW", stop)
    root.resizable(False, False)
    bg = "#102827"
    root.configure(bg=bg, padx=22, pady=17)
    root.geometry(f"+{max(0, root.winfo_screenwidth()-510)}+70")

    def label(size, color, **kwargs):
        widget = tk.Label(root, bg=bg, fg=color, font=("Segoe UI", size),
                          justify="left", anchor="w", **kwargs)
        widget.pack(fill="x")
        return widget

    heading = label(11, "#80e2bf")
    passage = label(13, "#f9f7e9", wraplength=422, height=6)
    progress = ttk.Progressbar(root, maximum=len(lines), length=425)
    progress.pack(fill="x", pady=10)
    row = tk.Frame(root, bg=bg)
    row.pack(fill="x", pady=5)
    try:
        name, pace = json.loads(PREFS.read_text())
    except (OSError, ValueError, TypeError):
        name, pace = "", ""
    rates = ("0.8", "0.9", "1.0", "1.1", "1.2", "1.35", "1.5")
    for title, values, initial, width in [("Voice", list(voices), name, 20),
                                           ("Speed", rates, pace, 6)]:
        tk.Label(row, text=title, bg=bg, fg="white").pack(side="left", padx=5)
        box = ttk.Combobox(row, values=values, state="readonly", width=width)
        box.set(initial if initial in values else ("1.0" if title == "Speed" else values[0]))
        box.pack(side="left", expand=True)
        box.bind("<<ComboboxSelected>>", lambda e: restart())
        if title == "Voice":
            voice = box
        else:
            speed = box
    buttons = tk.Frame(root, bg=bg)
    buttons.pack(fill="x", pady=12)
    for title, action in [("Back", lambda: restart(-1)), ("Pause", toggle),
                          ("Next", lambda: restart(1)), ("Stop", stop)]:
        button = tk.Button(buttons, text=title, command=action, relief="flat",
                           bg="#86ecc5" if title=="Pause" else "#254544",
                           fg=bg if title=="Pause" else "white", width=9,
                           font=("Segoe UI", 11), pady=5)
        button.pack(side="left", expand=True, padx=3)
        if title == "Pause":
            pause = button
    hint = label(10, "#b1c8c4", text="Ctrl + Alt + P   Pause / resume       Ctrl + Alt + K   Stop")
    restart()
    for fn in (hotkeys, produce, play):
        threading.Thread(target=guard, args=(fn,), daemon=True).start()
    poll()
    root.mainloop()


if __name__ == "__main__":
    try:
        lines = list(chunks(capture("--page" in sys.argv, int(sys.argv[2]) if len(sys.argv)>2 else None)))
        if not lines:
            raise RuntimeError("Select some English text first.")
        old = win32gui.FindWindow("TkTopLevel", TITLE)
        if old:
            win32gui.PostMessage(old, 0x10, 0, 0)
            time.sleep(.2)
        player()
    except Exception as error:
        messagebox.showerror("Pagevoice", str(error))

