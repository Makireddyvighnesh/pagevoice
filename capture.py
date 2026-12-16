import ctypes
import time
from contextlib import contextmanager

import win32api
import win32clipboard as clip
import win32gui

HTML = clip.RegisterClipboardFormat("HTML Format")
TEXT = clip.CF_UNICODETEXT


@contextmanager
def clipboard():
    for _ in range(40):
        try:
            clip.OpenClipboard()
            break
        except clip.error:
            time.sleep(0.015)
    else:
        raise RuntimeError("Clipboard busy. Please try again.")
    try:
        yield
    finally:
        clip.CloseClipboard()


def capture(page, expected=None):
    window = win32gui.GetForegroundWindow()
    if expected and window != expected:
        raise RuntimeError("Keep the page focused until the player appears.")
    if win32gui.GetClassName(window) in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"):
        raise RuntimeError("Focus a browser or document first.")
    for _ in range(200):
        if not any(win32api.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18)):
            break
        time.sleep(0.01)
    else:
        raise RuntimeError("Release the shortcut keys and try again.")

    def chord(letter):
        if win32gui.GetForegroundWindow() != window:
            raise RuntimeError("Keep the document focused until the player opens.")
        for key, flag in [(17, 0), (ord(letter), 0), (ord(letter), 2), (17, 2)]:
            win32api.keybd_event(key, 0, flag, 0)

    with clipboard():
        if clip.IsClipboardFormatAvailable(clip.CF_HDROP):
            raise RuntimeError(
                "Finish pasting your copied files before reading. Copy some text to continue."
            )
        # pywin32 raises on a valid zero count after sign-in or a clipboard clear.
        was_empty = ctypes.windll.user32.CountClipboardFormats() == 0
        saved = {}
        for fmt in (
            TEXT,
            HTML,
            clip.RegisterClipboardFormat("Rich Text Format"),
            clip.CF_DIB,
            clip.RegisterClipboardFormat("PNG"),
        ):
            if clip.IsClipboardFormatAvailable(fmt):
                saved[fmt] = clip.GetClipboardData(fmt)
    if page:
        chord("A")
        time.sleep(0.12)
    before = clip.GetClipboardSequenceNumber()
    chord("C")
    for _ in range(70):
        time.sleep(0.02)
        if clip.GetClipboardSequenceNumber() != before:
            break
    else:
        raise RuntimeError("Nothing copied. Select text or click inside the page and retry.")
    with clipboard():
        if not clip.IsClipboardFormatAvailable(TEXT):
            raise RuntimeError("No readable text. Try a text selection.")
        text = clip.GetClipboardData(TEXT)
        html = (
            clip.GetClipboardData(HTML) if page and clip.IsClipboardFormatAvailable(HTML) else None
        )
        if saved or was_empty:
            clip.EmptyClipboard()
            for fmt, value in saved.items():
                clip.SetClipboardData(fmt, value)
    return text, html
