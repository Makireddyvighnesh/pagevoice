"""Pagevoice's Windows entry point and local player."""

import ctypes
import json
import os
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox, ttk

import win32gui

from article import paragraphs
from capture import capture
from engine import VOICES, backend
from narration import group_phrases, passages
from playback import Playback

TITLE = "Pagevoice  |  Local reader"
PREFS = Path(os.environ["LOCALAPPDATA"]) / "Pagevoice" / "settings.json"
RATES = ("0.8", "0.9", "1.0", "1.1", "1.2", "1.35", "1.5")
BG, SURFACE, INK, MINT, FAINT = "#102526", "#1b3636", "#f2f3ea", "#9ce5c4", "#b0c5bf"


def hotkeys(events):
    user = ctypes.windll.user32
    msg = wintypes.MSG()
    for key in "PK":
        if not user.RegisterHotKey(None, ord(key), 0x4003, ord(key)):
            events.put(("warning", None, key))
    while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x312:
            events.put(("shortcut", None, chr(msg.wParam)))


def preferences():
    try:
        name, speed = json.loads(PREFS.read_text())
    except (OSError, ValueError, TypeError):
        name, speed = "", ""
    return (name if name in VOICES else next(iter(VOICES)), speed if speed in RATES else "1.0")


class Player:
    def __init__(self, lines, selection=False):
        # Keep the same clickable passages if the user auditions another voice.
        name, speed = preferences()
        if backend(VOICES[name]) == "supertonic":
            lines = list(group_phrases(lines))
        self.audio = Playback(lines)
        self.lines = lines
        self.index = 0
        self.state = "Preparing"
        self.root = root = tk.Tk()
        root.title(TITLE)
        root.protocol("WM_DELETE_WINDOW", self.stop)
        root.configure(bg=BG, padx=20, pady=16)
        width = min(530, root.winfo_screenwidth() - 40)
        height = min(585, root.winfo_screenheight() - 140)
        root.geometry(f"{width}x{height}+{root.winfo_screenwidth()-width-30}+50")
        root.minsize(440, 380)
        root.bind("<Escape>", lambda e: self.stop())

        top = self.row()
        self.label(top, "SELECTION" if selection else "ARTICLE", MINT).pack(side="left")
        self.status = self.label(top, "", INK)
        self.status.pack(side="right")
        self.progress = ttk.Progressbar(root, maximum=len(lines))
        self.progress.pack(fill="x", pady=(9, 13))

        self.sections = [
            i for i, line in enumerate(lines) if i == 0 or line.section != lines[i - 1].section
        ]
        if len(self.sections) > 1:
            self.menu = ttk.Combobox(
                root,
                state="readonly",
                font=("Segoe UI", 11),
                values=[lines[i].section or "Introduction" for i in self.sections],
            )
            self.menu.pack(fill="x", pady=(0, 9))
            self.menu.bind(
                "<<ComboboxSelected>>", lambda e: self.seek(self.sections[self.menu.current()])
            )
            self.menu.bind("<MouseWheel>", lambda e: "break")

        self.hint = self.label(root, "Ctrl + Alt + P   Pause / resume       Ctrl + Alt + K   Stop")
        self.hint.pack(side="bottom", pady=(10, 0))
        self.controls(name, speed)
        self.label(root, "Click a passage to play from there.").pack(side="bottom", pady=(6, 0))
        self.audio.seek(0, VOICES[self.voice.get()], float(self.speed.get()))
        threading.Thread(target=hotkeys, args=(self.audio.events,), daemon=True).start()
        self.audio.start()
        self.transcript()
        self.display(0, "Preparing")
        self.poll()

    def row(self, side="top", pady=0):
        frame = tk.Frame(self.root, bg=BG)
        frame.pack(fill="x", side=side, pady=pady)
        return frame

    def label(self, parent, text, fg=FAINT):
        return tk.Label(parent, text=text, bg=BG, fg=fg, font=("Segoe UI", 10))

    def controls(self, name, speed):
        buttons = self.row("bottom")
        actions = [
            ("Back", lambda: self.seek(self.index - 1)),
            ("Replay", self.replay),
            ("Pause", self.toggle),
            ("Next", lambda: self.seek(self.index + 1)),
            ("Stop", self.stop),
        ]
        for title, action in actions:
            primary = title == "Pause"
            button = tk.Button(
                buttons,
                text=title,
                command=action,
                relief="flat",
                cursor="hand2",
                bg=MINT if primary else SURFACE,
                fg=BG if primary else INK,
                width=6,
                font=("Segoe UI", 11),
                pady=4,
            )
            button.pack(side="left", expand=True, fill="x", padx=2)
            if primary:
                self.pause = button
        row = self.row("bottom", 12)
        self.voice, self.speed = tk.StringVar(value=name), tk.StringVar(value=speed)
        for label, choices, variable, width in [
            ("Voice", list(VOICES), self.voice, 18),
            ("Speed", RATES, self.speed, 6),
        ]:
            self.label(row, label).pack(side="left", padx=4)
            box = ttk.Combobox(
                row,
                values=choices,
                textvariable=variable,
                state="readonly",
                font=("Segoe UI", 10),
                width=width,
            )
            box.pack(side="left", expand=True, fill="x")
            box.bind("<<ComboboxSelected>>", self.change_voice)
            box.bind("<MouseWheel>", lambda e: "break")

    def transcript(self):
        panel = tk.Frame(self.root, bg=SURFACE)
        panel.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(panel)
        scroll.pack(side="right", fill="y")
        self.text = text = tk.Text(
            panel,
            bg=SURFACE,
            fg=FAINT,
            wrap="word",
            relief="flat",
            font=("Segoe UI", 12),
            height=4,
            width=10,
            padx=12,
            pady=10,
            spacing2=3,
            spacing3=8,
            cursor="hand2",
            yscrollcommand=scroll.set,
        )
        scroll.config(command=text.yview)
        text.pack(fill="both", expand=True)
        for line in self.lines:
            text.insert("end", line.text + "\n")
        text.tag_configure("active", background="#30594e", foreground=INK)
        text.config(state="disabled")
        text.bind("<Button-1>", self.jump)

    def jump(self, event):
        row = int(self.text.index(f"@{event.x},{event.y}").split(".")[0])
        if row <= len(self.lines):
            self.replay(row - 1)
        return "break"

    def replay(self, index=None):
        self.seek(self.index if index is None else index)
        if self.audio.paused:
            self.toggle()

    def seek(self, index):
        index = max(0, min(index, len(self.lines) - 1))
        self.audio.seek(index, VOICES[self.voice.get()], float(self.speed.get()))
        self.display(index, "Preparing")

    def change_voice(self, event):
        if self.state == "Voice failed":
            self.audio.paused = False
            self.pause.config(text="Pause")
        self.seek(self.index)
        try:
            PREFS.parent.mkdir(exist_ok=True)
            PREFS.write_text(json.dumps([self.voice.get(), self.speed.get()]))
        except OSError:
            pass

    def display(self, index, state):
        self.index, self.state = index, state
        status = "Sleeping" if self.audio.sleeping else "Paused" if self.audio.paused else state
        self.status.config(text=f"{status}    /    {index+1} of {len(self.lines)}")
        self.progress["value"] = index + 1
        row = index + 1
        self.text.tag_remove("active", "1.0", "end")
        self.text.tag_add("active", f"{row}.0", f"{row}.end")
        self.text.see(f"{row}.end")
        self.text.see(f"{row}.0")
        if len(self.sections) > 1:
            self.menu.current(sum(i <= index for i in self.sections) - 1)

    def toggle(self):
        if self.state == "Voice failed":
            self.seek(self.index)
        self.audio.paused = not self.audio.paused
        self.pause.config(text="Resume" if self.audio.paused else "Pause")
        self.display(self.index, self.state)

    def stop(self):
        self.root.destroy()
        os._exit(0)

    def poll(self):
        if self.audio.sleeping and not self.status.cget("text").startswith("Sleeping"):
            self.display(self.index, self.state)
        while not self.audio.events.empty():
            kind, reading, data = self.audio.events.get()
            if reading is not None and reading is not self.audio.current:
                continue
            if kind == "shortcut":
                self.toggle() if data == "P" else self.stop()
            elif kind == "warning":
                self.hint.config(text=f"Ctrl + Alt + {data} unavailable. Use the buttons.")
            elif kind == "fatal":
                messagebox.showerror("Playback failed", data)
                self.stop()
            elif kind == "error":
                self.pause.config(text="Resume")
                self.display(data[0], "Voice failed")
                messagebox.showerror("Try another voice or passage", data[1])
            elif kind == "position":
                self.display(data, "Reading")
            elif kind == "end":
                if data == len(self.lines) - 1:
                    self.stop()
                self.display(data + 1, "Preparing")
        self.root.after(50, self.poll)


def main():
    selection = "--page" not in sys.argv
    expected = int(sys.argv[2]) if len(sys.argv) > 2 else None
    text, html = capture(not selection, expected)
    lines = list(passages(paragraphs(html, text, selection=selection)))
    if not lines:
        raise RuntimeError("No article text found. Highlight a passage and press Ctrl+Alt+R.")
    old = win32gui.FindWindow("TkTopLevel", TITLE)
    if old:
        win32gui.PostMessage(old, 0x10, 0, 0)
        time.sleep(0.2)
    Player(lines, selection).root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        messagebox.showerror("Pagevoice", str(error))
