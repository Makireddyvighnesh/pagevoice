# Pagevoice

An offline English reader for Windows. Click inside an article, then press **Ctrl + Alt + G**. Wait for the player to appear before changing tabs. After capture you can switch tabs, close the article, or minimize the player.

| Shortcut | Action |
| --- | --- |
| Ctrl + Alt + G | Read the article in the focused page or document |
| Ctrl + Alt + R | Read only the highlighted text |
| Ctrl + Alt + P | Pause or resume during playback |
| Ctrl + Alt + K | Stop and unload the reader |

**Click any passage in the player to start there.** The current passage is highlighted. Use Replay to hear it again, the section menu to jump between headings, or Back and Next to move one passage. Changing speed or voice restarts the current passage. A new reading replaces the previous one. The player closes at the end.

Article mode looks for the body of the post. It skips navigation, side notes, figures, captions, tables, code blocks and trailing references. Section headings appear in the menu without interrupting speech. Technical terms, symbols and numbers are expanded for speech while the transcript keeps the original notation. Complex equations can still sound awkward.

For captions, tables, code or a page with unusual markup, highlight the part you want and press **Ctrl + Alt + R**. Selection mode bypasses the article filter. Plain text and PDF copies often lack the structure needed to separate a sidebar from the body.

### Install

On 64-bit Windows with Python 3.11 (including Tk and the py launcher), clone or extract the repository to a permanent folder. Run this from that folder in PowerShell.

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
~~~

Installation downloads dependencies and verifies the model downloads with SHA-256. It builds a small .NET Framework shortcut listener, starts it and registers a current-user logon task with standard privileges. If Task Scheduler is unavailable, the installer uses a Startup shortcut. Only the listener runs at sign-in. It uses RegisterHotKey for two combinations and passes the active window handle to the reader. No browser extension, server or API key is required.

### If shortcuts stop responding

Search for Pagevoice in Start and open it. Hover over its information icon in the notification area to check shortcut availability. A busy shortcut retries every five seconds while the other remains usable. Double-click the icon for help.

### Voices

New installs start with **F5 / British**. **F1 / American** and **M2 / American** share the same [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) model. Pagevoice uses the [quantized ONNX export](https://huggingface.co/csukuangfj2/sherpa-onnx-supertonic-3-tts-int8-2026-05-11) locally. When you begin a reading with these voices, short sentences in the same paragraph can share a passage so the model hears a question and its follow-up together. The transcript keeps decimal notation while the voice receives the digits after the point as words.

After updating an older checkout, rerun the installer to download the new weights and choose a voice in the player. Existing preferences are saved in %LOCALAPPDATA%\Pagevoice\settings.json. For lower memory usage choose Piper [Amy](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/amy/medium) or [Lessac](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/medium). The [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) voices, including Narrator and Story, remain available.

The reader loads one voice model on demand, uses three CPU threads for inference and buffers at most two upcoming passages. Audio output warms up while the model loads. Paragraphs have a longer pause than sentences. Selection mode joins wrapped prose and removes duplicated math renderings when it can identify them.

After five seconds paused, Pagevoice closes the sound device. After **five minutes paused**, it releases the model and displays Sleeping. Resume continues from the same audio position. The transcript and a small amount of buffered speech remain in memory. Stop or reaching the end closes the player immediately. Playing a long article never triggers the idle timer.

Kokoro weights and voices come from [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). Models and dependencies retain their own licenses. Running the virtual environment's python.exe with engine.py benchmarks Kokoro and creates short local WAV samples.

### Capture and privacy

The reader uses Ctrl+A for whole pages, then Ctrl+C, or just Ctrl+C for selections. Click the article body first. Text fields, embedded frames and PDF viewers may only expose their focused content. Copied HTML is filtered for article text when available. Some sites include menus or block copying. Scanned documents need OCR first. Whole-page capture leaves the text selected.

Speech runs locally. Pagevoice does not save document text or upload it. Windows clipboard history, sync and other clipboard managers may retain copied text. The reader tries to restore prior text, HTML, RTF and common images. Other formats may be lost. Avoid copying sensitive content. Shortcuts may conflict with other software.

### Remove

Stop playback. Choose Exit Pagevoice from the tray icon. In Task Scheduler remove the Pagevoice task named for your Windows account. Delete Pagevoice.lnk from shell:programs and, if present, shell:startup. Delete the installation folder and optionally %LOCALAPPDATA%\Pagevoice. To restart the listener manually, open Pagevoice.exe.

### Code and tests

The Windows helper in `Launcher.cs` starts `reader.py` on demand. `capture.py` handles the clipboard. `article.py` extracts body paragraphs and section labels. `narration.py` splits sentences and normalizes the speech copy. `engine.py` loads the voices. `playback.py` handles buffering, seeking and sound output.

Run .venv\Scripts\python.exe -m unittest -v from the project directory. For a playback check, open a long article, start reading, switch tabs, pause, resume and stop. Repeat with a single highlighted paragraph.
