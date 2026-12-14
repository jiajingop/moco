=======================
MOCO Desktop Pet (v1.0)
=======================

<img src="icon_girl.png" width="88" align="right" alt="MOCO">

中文（README.md） · English（README_EN.md） · English release notes（RELEASE_NOTES_EN.md） · 完整使用手册（USER_GUIDE_zh.md） · Full guide (EN)（USER_GUIDE_EN.md） · Changelog（CHANGELOG.md）

A white-haired chibi girl who sits in the corner of your Windows desktop and works with you: when you type, her hands tap along on her own little keyboard; when you talk, she understands, answers, and can reply in your own voice.

Everything runs locally (the cloud LLM is optional). Only the edge-tts online voices need a network connection — everything else works offline.

  Just want to use it? Grab MOCOAI_安装程序_v1.0.exe (95 MB) from Releases（https://github.com/jiajingop/moco/releases）, then click Next a few times.
  Want to change the code? See Quick start below and run from source.

------------------------------------------------------------

Features
------------

· Artwork pet: drop any PNG onto her and she wears it. The app removes the background, finds the mouth and the four keyboard corners, and puts her hands on your keyboard.
· Lip sync: driven by microphone level or TTS audio; supplying a closed-mouth plus an open-mouth image makes it much more accurate.
· Typing reactions: real global key events drive her hands, float letters above her head, and pop letters out of the keycaps. Five key-click sounds.
· Voice conversation: five edge-tts online voices → local faster-whisper recognition → local ollama, the bundled ai_brain.py, or any OpenAI-compatible cloud endpoint.
· Voice cloning: F5-TTS zero-shot. Record 12 seconds on the spot, or clone from an existing recording. Local service on 11435.
· Chat assistant: watches a WeChat / QQ window and drafts a reply when a message arrives (asks you first by default; never auto-sends unless enabled).
· Environment self-check: one panel showing which package is missing, how far each model download got, and whether torch is the CUDA build.
· Four UI languages: 中文 / English / 日本語 / 한국어. Switch from the top-level Language menu, Chinese by default, no restart needed — top-level and nested menus plus the tray tooltip all follow.

------------------------------------------------------------

Requirements
------------

  Item    Requirement
  OS      Windows 10 / 11 x64
  Python  3.10 or 3.11 (torch / f5-tts wheels are incomplete on 3.12+)
  GPU     Optional. An NVIDIA card makes cloning and local LLMs much faster; CPU works but is slow

------------------------------------------------------------

Download the installer
----------------------

  File                                                                                Size   Notes
  MOCOAI_安装程序_v1.0.exe in Releases（https://github.com/jiajingop/moco/releases）  95 MB  Double-click → Next → a MOCO icon appears on the desktop

  95 MB exceeds GitHub's 25 MB per-file web upload limit, so the installer lives in Releases rather than the repository itself.

The installer is the same code as the source tree, just with a Python runtime bundled:

· It does not launch automatically after installing; start it from the desktop icon
· First launch shows a window in about 1 second
· Model weights are not bundled; download them on demand via right-click → Environment & model check
· The install directory includes USER_GUIDE_zh.html (double-click to read, no Markdown viewer needed) and 打开日志.bat

  Repackaging after code changes: installer/version_info.txt + installer/佳佳桌宠.iss, PyInstaller then Inno Setup; the output lands in the directory configured in the .iss.

------------------------------------------------------------

Quick start
------------

    git clone https://github.com/jiajingop/moco.git
    cd moco

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt

    python pet.py --slot girl --pos right

Or create .venv and double-click run.bat.

Once running, right-click the pet or the tray icon for the menu. First launch takes about a second; logs go to %TEMP%\pet_ask.log.

【Using your own artwork】

The repository ships no character art (assets_girl/ is an empty directory) — on first launch you see a built-in vector placeholder head. That is expected.

Drop your image onto her. Artwork guidelines:

  Portrait PNG, chibi three-head proportions, sitting on a small wooden stool, a small desk with a white keyboard in front, both hands resting on the keys, flat or transparent background, one character only.

Two images are better than one: a closed mouth and a slightly open mouth. The first is used as closed, the second as open, which improves lip sync noticeably. The app removes the background, measures the mouth, finds the keyboard corners, saves it under assets_lib/<image name>/, and you can switch back any time via right-click → Appearance → Another character.

------------------------------------------------------------

Optional components
-------------------

【1. Voice cloning (F5-TTS)】

    :: With an NVIDIA card (CUDA 12.8)
    pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128

    pip install -r requirements-tts.txt

    :: On a slow connection in China
    set HF_ENDPOINT=https://hf-mirror.com

    python clone_tts.py --serve --port 11435

First launch downloads the F5TTS_v1_Base weights (~1.3 GB) into
%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS.

The pet connects to 11435 automatically. Right-click → Voice & lip sync → Voice shows the engine status; click "Record a sample now" to create your first voice.

【2. Speech recognition / on-screen OCR】

    pip install -r requirements-ai.txt

whisper models (tiny / base / small) download on first use.

【3. Local LLM】

Install ollama（https://ollama.com/）, then:

    ollama pull qwen2.5:1.5b

The pet connects to http://127.0.0.1:11434. Without ollama it uses the bundled ai_brain.py, which proxies any OpenAI-compatible endpoint to 11434.

Cloud brains are configured under AI chat → Which brain → Cloud model; Zhipu GLM and SiliconFlow (both OpenAI-compatible) are supported. With no key it always uses the local model, so you never see "cloud selected but it errors the moment you type".

------------------------------------------------------------

Project layout
--------------

    MOCO-Desktop-Pet/
    ├─ pet.py               main program (window / lips / typing / menus / chat)
    ├─ env_check.py         environment & model panel
    ├─ typing_watch.py      reads the focused input box, floats what you really typed
    ├─ aud_mute.py          mutes the system while recording
    ├─ clone_tts.py         F5-TTS cloning service (11435)
    ├─ asr_once.py          one-shot speech recognition
    ├─ ai_brain.py          OpenAI-compatible proxy (11434)
    ├─ chat_helper.py       chat assistant (WeChat / QQ screen reading)
    ├─ download_model.py    model downloader
    ├─ gen_voice_pack.py    offline voice pack generator
    ├─ assets_girl/         default character (character.png / mouth_open.png)
    ├─ assets_lib/          dropped-in characters, one folder each
    ├─ installer/           PyInstaller version resources, md → html converter
    ├─ config.example.json  settings template
    ├─ USER_GUIDE_zh.md          full manual, Chinese
    ├─ USER_GUIDE_EN.md     full manual, English
    ├─ README.md / README_EN.md
    ├─ RELEASE_NOTES_EN.md  v1.0 release notes (English)
    └─ CHANGELOG.md

Generated at runtime: config_girl.json (machine config, contains your key — do not commit), voice_samples/, voices/, voice_out/.

------------------------------------------------------------

Configuration
-------------

    copy config.example.json config_girl.json

Common keys:

  Key                            Meaning
  voice                          Current voice (zh-CN-XiaoxiaoNeural style name, or a cloned voice name)
  lang                           UI language: zh / en / ja / ko
  ai_mode                        local / cloud
  ai_cloud_key / ai_cloud_model  Cloud brain key and model
  ollama_model                   Model name inside ollama, e.g. qwen2.5:1.5b
  scale                          Character size (1.0 = 100 %)
  preload_local                  Preload the local model at startup; false by default

Full field list: config.example.json and §10 of USER_GUIDE_EN.md.

------------------------------------------------------------

FAQ
------------

Double-clicking does nothing / stuck on a splash
Check %TEMP%\pet_ask.log and %TEMP%\pet_crash.log. A current build shows a window within about a second; if nothing appears after 30 s, post the last few dozen lines of those logs.

It crashes when I type in another window
Make sure ime_letters is false. When true it walks the UIA tree of another process, which natively crashes (access violation) in some apps — hence the default.

ResolutionImpossible
Newer opencv-python requires numpy>=2, while f5-tts on 3.10 requires numpy<=1.26.4. Don't install opencv into the cloning environment, or pin numpy==1.26.4.

Port already in use
11434 (local brain) and 11435 (voice cloning) — close the process holding the port or change it.

Can I run two on one machine?
No. A file lock plus a window-title check allow only one; force a second with --allow-dup.

------------------------------------------------------------

Command line
------------

    python pet.py [--slot girl|boy] [--pos left|right] [--allow-dup] [--preview <image path>]

--preview renders a preview only: no window, no services. Handy for debugging artwork and mouth calibration.

------------------------------------------------------------

License
------------

MIT, see LICENSE（LICENSE）.

Third-party components:

· F5-TTS（https://github.com/SWivid/F5-TTS） (MIT) — voice cloning
· faster-whisper（https://github.com/SYSTRAN/faster-whisper） (MIT) — speech recognition
· edge-tts（https://github.com/rany2/edge-tts） (GPL-3.0) — online voices
· Qt for Python / PySide6（https://doc.qt.io/qtforpython/） (LGPL-3.0)
· ollama（https://github.com/ollama/ollama） (MIT) — local LLMs

The repository contains no model weights, no character art and no offline voice packs; prepare those yourself as described above.

------------------------------------------------------------

Notes
------------

This started as a personal desktop pet on one laptop and grew from there, so the code style optimizes for "it runs and it's easy to change". Issues and PRs welcome: new characters, new actions, other TTS backends.
