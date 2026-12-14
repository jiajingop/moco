# MOCO Desktop Pet

### 中 · EN · 日本語 · 한국어 — a Windows desktop pet that types with you

A white-haired chibi girl sits in the corner of your Windows desktop and works alongside you: when you type, her hands tap on her own little keyboard; when you talk, she understands, answers, and can even reply in **your own cloned voice**.

Everything runs locally. The cloud LLM is optional — only the online voices need a network connection.

## Download

**[⬇ MOCOAI_安装程序_v1.0.exe](https://github.com/jiajingop/moco/releases/tag/v1.0)** — 95 MB · Windows 10 / 11 x64

Double-click, click Next a few times, then launch from the desktop icon.

- Dependencies and model weights are **not** bundled; install what you need from right-click → Environment & model check
- About 1 second from click to window
- Does not auto-start after installing

## Features

- **Four UI languages** — 中文 / English / 日本語 / 한국어. Switch from the top-level `Language` menu; Chinese by default; no restart needed (top-level and nested menus plus the tray tooltip all follow).
- **Your own artwork** — drop any PNG onto her. The app removes the background, finds the mouth and the four keyboard corners, and puts her hands on your keyboard. A closed-mouth plus an open-mouth image gives much better lip sync.
- **Lip sync** — driven by microphone level or TTS audio.
- **Typing reactions** — real global key events drive her hands, float letters above her head, pop letters out of the keycaps. Five key-click sounds.
- **Voice conversation** — five edge-tts online voices → local faster-whisper recognition → local ollama, the bundled `ai_brain.py`, or any OpenAI-compatible cloud endpoint.
- **Voice cloning** — F5-TTS zero-shot: record 12 seconds on the spot, or clone from an existing recording. Local service on port 11435.
- **Chat assistant** — watches a WeChat / QQ window and drafts a reply when a message arrives (asks first by default).
- **Desktop thermometer** — a transparent mini thermometer pinned to her corner, with today's and tomorrow's range.
- **Environment self-check** — one panel showing which package is missing, download progress for each model, and whether torch is the CUDA build.

## Requirements

| Item | Requirement |
|---|---|
| OS | Windows 10 / 11 x64 |
| Python (source build only) | 3.10 or 3.11 |
| GPU | Optional — an NVIDIA card makes cloning and local LLMs much faster |

## Run from source

The source bundle is `MOCO_v1.0.zip` in this repository. Unzip it, then:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python pet.py --slot girl --pos right
```

Or double-click `启动桌宠.bat` (`run.bat` in the ASCII-name build).

Right-click the pet or the tray icon for the menu. Logs: `%TEMP%\pet_ask.log`.

The repository ships **no character art** (`assets_girl/` is empty), so on first launch you see a built-in placeholder head — that is expected. Drop your own PNG onto her to replace it.

## Documentation

Both manuals are included in the installer (`使用说明.html`, `USER_GUIDE_EN.html`) and inside `MOCO_v1.0.zip`:

- `使用说明.md` — full manual, Chinese
- `USER_GUIDE_EN.md` — full manual, English

## Optional components

**Voice cloning (F5-TTS)**

```bat
pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements-tts.txt
set HF_ENDPOINT=https://hf-mirror.com
python clone_tts.py --serve --port 11435
```

**Local LLM**

```bat
ollama pull qwen2.5:1.5b
```

The pet connects to `http://127.0.0.1:11434`. Without ollama it uses the bundled `ai_brain.py`.

## Configuration

`config.example.json` → copy to `config_girl.json`. Common keys: `lang` (`zh`/`en`/`ja`/`ko`), `voice`, `ai_mode`, `ai_cloud_key`, `ai_cloud_model`, `ollama_model`, `scale`, `preload_local`.

## FAQ

- **Nothing happens on double-click** — a previous instance is running (singleton lock); quit from the tray first.
- **She ignores me** — check right-click → status line: the mic level must move while you speak.
- **Long silence, only "I'm thinking"** — slow network or waiting on the cloud; try a local model.
- **Cloned voice is silent** — the cloning service is not up; run `启动我的声音.bat`.
- **Can I run two on one machine?** — No. Use `--allow-dup` only for debugging.

## License

MIT. Third-party: F5-TTS (MIT), faster-whisper (MIT), edge-tts (GPL-3.0), PySide6 (LGPL-3.0), ollama (MIT).

The repository contains no model weights and no character art.
by naleng.com & naleng.cn
