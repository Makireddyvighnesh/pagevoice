import ctypes
import re
import textwrap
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
            time.sleep(.015)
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
        time.sleep(.01)
    else:
        raise RuntimeError("Release the shortcut keys and try again.")

    def chord(letter):
        if win32gui.GetForegroundWindow() != window:
            raise RuntimeError("Keep the document focused until the player opens.")
        for key, flag in [(17, 0), (ord(letter), 0), (ord(letter), 2), (17, 2)]:
            win32api.keybd_event(key, 0, flag, 0)

    with clipboard():
        if clip.IsClipboardFormatAvailable(clip.CF_HDROP):
            raise RuntimeError("Finish pasting your copied files before reading. Copy some text to continue.")
        # pywin32 raises on a valid zero count after sign-in or a clipboard clear.
        was_empty = ctypes.windll.user32.CountClipboardFormats() == 0
        saved = {}
        for fmt in (TEXT, HTML, clip.RegisterClipboardFormat("Rich Text Format"),
                    clip.CF_DIB, clip.RegisterClipboardFormat("PNG")):
            if clip.IsClipboardFormatAvailable(fmt):
                saved[fmt] = clip.GetClipboardData(fmt)
    if page:
        chord("A")
        time.sleep(.12)
    before = clip.GetClipboardSequenceNumber()
    chord("C")
    for _ in range(70):
        time.sleep(.02)
        if clip.GetClipboardSequenceNumber() != before:
            break
    else:
        raise RuntimeError("Nothing copied. Select text or click inside the page and retry.")
    with clipboard():
        if not clip.IsClipboardFormatAvailable(TEXT):
            raise RuntimeError("No readable text. Try a text selection.")
        text = clip.GetClipboardData(TEXT)
        html = clip.GetClipboardData(HTML) if page and clip.IsClipboardFormatAvailable(HTML) else None
        if saved or was_empty:
            clip.EmptyClipboard()
            for fmt, value in saved.items():
                clip.SetClipboardData(fmt, value)
    if html:
        text = article(html, text)
    return text


def article(html, fallback):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html.decode("utf-8", "replace"), "html.parser")
    for node in soup.select("nav, aside, footer, script, style, button, [role=navigation], [aria-hidden=true]"):
        node.decompose()
    main = max(soup.select("article, main, [role=main]"), key=lambda n: len(n.get_text()), default=soup)
    lines = [n.get_text(" ", strip=True) for n in main.select("h1,h2,h3,h4,p,li,blockquote")
             if not n.find_parent(["li", "blockquote"])]
    result = "\n".join(lines)
    return result if len(result) > max(80, len(fallback)*.35) else fallback


def chunks(text):
    pending = ""
    for line in text.splitlines():
        line = re.sub(r"https?://\S+", "link", " ".join(line.split()))
        if not re.search(r"[a-zA-Z0-9]", line):
            continue
        if line[-1] not in '.?!:;,"':
            line += "."
        for sentence in re.split(r"(?<=[.!?]) +", line):
            for part in textwrap.wrap(sentence, 185, break_on_hyphens=False):
                if pending and len(pending) + len(part) > 175:
                    yield pending
                    pending = ""
                pending = (pending + " " + part).strip()
                if len(pending) >= 65:
                    yield pending
                    pending = ""
    if pending:
        yield pending

