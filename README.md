# Pagevoice

Listen to English articles, documentation, or highlighted text on Windows. Once the player opens, you can switch tabs or close the page and keep listening.

Speech runs offline on your CPU. You don't need a GPU, browser extension, account, or API key.

**Listen to a 9-second sample** · [F5 British](https://raw.githubusercontent.com/Makireddyvighnesh/pagevoice/main/docs/samples/f5.mp3) · [F1 American](https://raw.githubusercontent.com/Makireddyvighnesh/pagevoice/main/docs/samples/f1.mp3) · [M2 American](https://raw.githubusercontent.com/Makireddyvighnesh/pagevoice/main/docs/samples/m2.mp3)

[Install](#install) · [Shortcuts](#shortcuts) · [Choose a voice](#choose-a-voice) · [Troubleshooting](#troubleshooting) · [Uninstall](#uninstall)

## Install

You'll need **64-bit Windows** and **Python 3.11** with the Python launcher (`py`) and Tk. Setup downloads about **392 MB of model files** plus Python packages. After setup, you can read offline.

1. [Download the ZIP](https://github.com/Makireddyvighnesh/pagevoice/archive/refs/heads/main.zip) and extract it somewhere you'll keep it. The shortcuts point to this folder.
2. Open the folder containing `install.ps1`. Type `powershell` in File Explorer's address bar and press Enter.
3. Run the installer in that PowerShell window.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

> **Try it here.** Highlight this paragraph and press **Ctrl + Alt + R**. Release the keys and wait for the player to open. Now switch tabs. You should still hear the rest of this paragraph.

## Shortcuts

| Shortcut | Action |
| --- | --- |
| **Ctrl + Alt + G** | Read the article. Click inside the article body first. |
| **Ctrl + Alt + R** | Read just the text you've highlighted. |
| **Ctrl + Alt + P** | Pause or resume from any tab. |
| **Ctrl + Alt + K** | Stop playback and close the player. |

**Article mode** looks for the main text and skips menus, captions, side notes, tables, code blocks, and references when the page structure allows it. Use the section menu to jump to a heading.

**Selection mode** is useful for a single paragraph, a caption, a code example, or a PDF with selectable text. It also works in desktop apps that support copying text.

Click a passage in the transcript to start there. **Replay** repeats it. **Back** and **Next** move one passage at a time. Starting another reading replaces the current one.

## Choose a voice

Use **Voice** and **Speed** in the player. Changing either restarts the current passage so you can compare settings. Pagevoice remembers both for next time.

| If you want… | Try |
| --- | --- |
| British narration | **F5** (default) |
| American narration | **F1** or **M2** |
| Lower memory use | **Amy** or **Lessac** |
| More voice options | **Narrator**, **Story**, **Heart**, **Bella**, **Michael**, **Emma**, or **George** |

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Setup can't find `py` | Install Python 3.11 with the Windows launcher and Tk, then reopen PowerShell. |
| Nothing happens when I press a shortcut | Open **Pagevoice** from Start. Hover over its information icon in the system tray to check which shortcuts are ready. |
| A shortcut says **busy** | Check for a conflicting shortcut in another app. Pagevoice retries every five seconds. |
| It reads the address bar, menus, or the wrong paragraph | Click inside the article and retry. For precise control, highlight the passage and press **Ctrl + Alt + R**. |
| Nothing is copied | Try copying a sentence manually. Some pages block copying. Scanned PDFs need OCR before you can select text. |
| It asks me to finish pasting files | Paste the files where you want them, then copy some text to replace the file selection on the clipboard. |
| The player says **Sleeping** | Press **Ctrl + Alt + P** to continue where you paused. |
| A voice is missing or fails to load | Rerun the [installer](#install) from the project folder. It checks the model files and downloads missing or damaged ones. |

## Privacy and memory

- **Documents stay local.** Pagevoice doesn't save or upload your text. It saves your voice and speed in `%LOCALAPPDATA%\Pagevoice\settings.json`.
- **Capture uses the clipboard.** Article mode selects all and copies, leaving the page selected. Selection mode copies only the highlight. Pagevoice tries to restore the previous clipboard, but some formats can be lost. Windows clipboard history, sync, and other apps may retain copied text.
- **Models load on demand.** Only the shortcut listener starts at sign-in. After five minutes paused, Pagevoice unloads the model and keeps your place. Stopping or finishing closes the player and releases the model immediately.

## Update

If you downloaded the ZIP, extract the latest version over the same folder. If you cloned the repository, run `git pull --ff-only` there. Then rerun the [install command](#install). Your voice and speed preferences carry over.

## Uninstall

1. Stop playback. Right-click the Pagevoice tray icon and choose **Exit Pagevoice**.
2. In **Task Scheduler Library**, delete `Pagevoice-<your Windows username>` if present.
3. Press **Win + R**, enter `shell:programs`, and delete the Pagevoice shortcut. Check `shell:startup` for a second shortcut and remove it if present.
4. Delete the Pagevoice installation folder. To remove saved preferences too, delete `%LOCALAPPDATA%\Pagevoice`.

## Development

<details>
<summary>Source files, tests, and model credits</summary>

| Component | Files |
| --- | --- |
| Windows shortcuts and sign-in | [Launcher.cs](Launcher.cs), [shortcuts.ps1](shortcuts.ps1) |
| Clipboard and article extraction | [capture.py](capture.py), [article.py](article.py) |
| Sentence grouping and pronunciation | [narration.py](narration.py) |
| Voice models and speech generation | [engine.py](engine.py), [supertonic.py](supertonic.py) |
| Player, buffering, and idle sleep | [reader.py](reader.py), [playback.py](playback.py) |

Run the tests from the project folder after installation.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

The [installer](install.ps1) verifies model downloads with SHA-256. Models and dependencies retain their respective licenses.

- **F5, F1, M2** use [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) via the [quantized ONNX export](https://huggingface.co/csukuangfj2/sherpa-onnx-supertonic-3-tts-int8-2026-05-11).
- **Amy and Lessac** use Piper's [Amy](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) and [Lessac](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/medium) models.
- **The remaining voices** use [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) via [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). Narrator and Story blend several Kokoro voices.

</details>
