# MOCO Desktop Pet (v1.1.5)

<img src="icon_girl.png" width="88" align="right" alt="MOCO">

[中文](README.md) · [English](README_EN.md) · [Full guide (EN)](USER_GUIDE_EN.md) · [简体手册](使用说明.md) · [繁體手冊](使用說明_繁體.md) · [日本語](USER_GUIDE_JA.md) · [한국어](USER_GUIDE_KO.md) · [Changelog](CHANGELOG.md)

A white-haired chibi girl who sits in the corner of your Windows desktop and works with you: when you type, her hands tap along on her own little keyboard; when you talk, she understands, answers, and can reply in **your own voice**.

Everything runs locally (the cloud LLM is optional). Only the edge-tts online voices and the weather need a network connection — everything else works offline.

> **Just want to use it?** Download **[MOCOAI_v1.1.6.exe (170.7 MB)](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6.exe)** and click Next a few times; installed size is about 327 MB / 1470 files, portable Python included — no system Python needed.
> **Want to change the code?** See Quick start below.

---

## Features

- **Power use**: about 5% CPU and 180 MB RAM when idle, no VRAM; only local-model chat uses roughly 1.5 GB of VRAM.
- **Factory defaults**: character = white-haired girl (`桌宠_03_少女`), menu = dusk skin at 47%, background = **green code wall**, all three switches (local / OLLAMA / online) off, no cloud key.
- **Artwork pet**: drop any PNG onto her and she wears it. The app removes the background, finds the mouth and the four keyboard corners, and puts her hands on your keyboard.
- **Lip sync**: driven by microphone level or TTS audio; a closed-mouth plus an open-mouth image makes it much more accurate.
- **Typing reactions**: real global key events drive her hands, float letters above her head, and pop letters out of the keycaps. Five key-click sounds.
- **Voice chat**: sixteen edge-tts online voices (5 zh-CN / 3 zh-TW / 4 en / 2 ja / 2 ko, picked per sentence by language) → faster-whisper local recognition → local ollama / bundled `ai_brain.py` / any OpenAI-compatible cloud endpoint.
- **Voice cloning**: F5-TTS. Record 12 seconds on the spot, or clone from an existing recording. Local service on port `11435`.
- **Sound without a network**: local voice pack → on-device cloning engine → Windows system voice, three fallbacks.
- **Chat helper**: one top-level row split in two - left half is the switch (**off by default**, never touches your chat window while off), right half is `Settings ▸` (locked while off; switching off also turns the items inside off). While on it watches WeChat / QQ windows and drafts a reply for you.
- **Environment panel**: one screen shows which package is missing, where the models are, whether torch is the CUDA build.
- **Five UI languages**: 中文 / 繁體中文 / English / 日本語 / 한국어, switched on the right-click row "语言 Language" — no restart.
- **Card-style menu floating on the desktop**: no panel behind it, rounded cards hover over the wallpaper; the name row is pinned on top and can be renamed in place.
- **Style switcher**: five thumbnails under the name, the middle one is current — click a side one to rotate; scroll on it to zoom into a close-up.
- **Chat window grows out of the head bubble**: click the icon or press **numpad `.`**; the bottom bar has a tri-state Online switch.
- **Online update**: the version row probes GitHub by itself — red dot = up to date, green dot = the build really exists (click to download).

---

## Download

| File | Size | How |
|---|---|---|
| [MOCOAI_v1.1.6.exe](https://github.com/jiajingop/moco/releases/download/1.1.6/MOCOAI_v1.1.6.exe) | 170.7 MB | Installer: Next-Next, creates shortcuts, installs about 327 MB / 1470 files, clean uninstall |
| `MOCOAI_v1.1.6_目录版.zip` | 189.3 MB | Portable folder: extract `MOCOAI\`, run `启动MOCO.bat`, writes no registry |
| `MOCOAI_v1.1.6_portable.exe` | 186.9 MB | Single exe: 20–30 s slower on first launch (it unpacks itself) |
| `MOCO_v1.1.5_离线依赖包.zip` | 3.25 GB | 189 wheels + scripts: installs torch / PySide6 / faster-whisper offline, parallel, torch last |

Installers live only in Releases, not in the repository. **The 3.25 GB offline pack exceeds GitHub's 2 GB per-file limit, so it is hosted on a netdisk.**

> **Publishing**: from 1.1.5 on, **one tag per version, tag name = version number** (e.g. `1.1.5`), holding `MOCOAI_v<version>.exe` and `MOCOAI_v<version>_test.exe`. The old `1.1.1` folder has been renamed to `1.1.3` (it still carries the 1.1.0 / 1.1.1 / 1.1.3 builds) — **never delete or rename it again**, legacy direct links depend on it. The updater asks `releases/tags/<version>` first and only falls back to `UPDATE_FOLDER_LOCK = "1.1.3"`.

**Dependencies won't install?** Extract the offline pack into the program folder (named `yilai` or `moco_offline`), then run `一键安装依赖.bat`: it locates the install, stops a running instance, checks `wheels_manifest.txt`, downloads and installs in parallel, and **installs torch / torchaudio last, on their own**. Already-installed packages are skipped.

**Offline voice pack**: 5 official voices + local cloning references, 165 files / 5.5 MB.

- Installer build: `runtime` and the voice pack ship inside — offline sound works out of the box.
- Source build: the pack is folded into `voice_offline.zip`; extract it next to `pet.py` to get `voice_pack\` and `voice_local\`. Without it the app still runs, just via the system voice.
- Rebuild it yourself with `python gen_voice_pack.py` (`voice_pack\index.json` is the index).

---

## Requirements

| Item | Requirement |
|---|---|
| OS | Windows 10 / 11 x64 |
| Python | 3.10 or 3.11 (3.12+ lacks wheels for torch / F5-TTS) |
| GPU | Optional. An NVIDIA card makes cloning and local models much faster; CPU works, just slower |

---

## Quick start

```bat
git clone https://github.com/jiajingop/moco.git
cd moco

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python pet.py --slot girl --pos right
```

Or use the three batch files in the repo root (easiest for newcomers):

| File | What it does |
|---|---|
| `1_一键安装.bat` | Creates `.venv` and installs dependencies; optional local LLM / voice clone. Safe to re-run |
| `2_启动桌宠.bat` | Launches the pet (same as `pet.py --slot girl --pos right`) |
| `3_编辑工具.bat` | Numbered menu: keyboard placement / floating letters, mouse placement, arms & fingers, left/right hand, key-glow art, re-cutout |

Right-click her or the tray icon for the menu; logs land in `%TEMP%\pet_ask.log`.

### Bring your own artwork

The repository ships **no character art** — the first launch shows a built-in vector placeholder head. That is expected.

Drop an image onto her. Art guidelines:

> Portrait, PNG, chibi (three heads tall), sitting on a small wooden stool, white keyboard on a small desk in front, both hands resting on it, plain or transparent background, one character only.

Two images are better: one closed mouth, one slightly open — the first becomes the closed frame, the second the open one, and lip-sync gets much better. The app removes the background, measures the mouth and the keyboard corners, and stores everything under `assets_lib/<image name>/`.

---

## Optional components

### 1. Voice cloning (F5-TTS)

```bat
:: With an NVIDIA card (CUDA 12.8)
pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128

pip install -r requirements-tts.txt

:: Slower networks in China
set HF_ENDPOINT=https://hf-mirror.com

python clone_tts.py --serve --port 11435
```

The first run downloads the `F5TTS_v1_Base` weights (~1.3 GB) into
`%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS`.

### 2. Speech recognition / screen OCR

```bat
pip install -r requirements-ai.txt
```

Whisper models (tiny / base / small) download on first use.

### 3. Local LLM

Install [ollama](https://ollama.com/), then:

```bat
ollama pull qwen2.5:1.5b
```

The pet connects to `http://127.0.0.1:11434`. Without ollama you can use the bundled `ai_brain.py`, which proxies any OpenAI-compatible endpoint onto 11434.

Cloud brains are configured under "AI chat → Connection & settings" — any OpenAI-compatible provider works. **With no key set it always falls back to local**, so it never looks like cloud and then errors out.

---

## Repository layout

```
MOCO-Desktop-Pet/
├─ pet.py               main program (window / lips / typing / menu / chat)
├─ env_check.py         environment & model panel (multi-source speed test, 16-thread download)
├─ dl_whl.py            ranged downloader for big wheels (resume, 90-second stall guard)
├─ typing_watch.py      reads the focused input box, floats the letters you type
├─ clone_tts.py         F5-TTS cloning service (11435)
├─ ai_brain.py          OpenAI-compatible proxy (11434)
├─ chat_helper.py       chat helper (WeChat / QQ screen reading)
├─ download_model.py    model downloader
├─ gen_voice_pack.py    builds the offline voice pack
├─ voice_pack/          offline voice pack (5 official voices)
├─ voice_local/         local cloning references (ref.wav + ref.txt)
├─ assets_girl/         default character folder
├─ assets_lib/          dropped-in characters, one folder each
├─ installer/           PyInstaller specs / Inno Setup script / packaging tools
├─ config.example.json  config template
├─ 使用说明.md           full guide (Simplified Chinese)
├─ 使用說明_繁體.md      full guide (Traditional Chinese)
├─ USER_GUIDE_EN.md     full guide (English)
├─ USER_GUIDE_JA.md     取扱説明書 (Japanese)
├─ USER_GUIDE_KO.md     사용 안내서 (Korean)
├─ README.md / README_EN.md
├─ RELEASE_NOTES_1.1.5.md
└─ CHANGELOG.md
```

Generated at runtime: `config_girl.json` (**contains your keys — never commit it**), `voice_samples/`, `voices/`, `voice_out/`.

---

## Configuration

```bat
copy config.example.json config_girl.json
```

Common keys (full table in `USER_GUIDE_EN.md`, section 8):

| Key | Meaning |
|---|---|
| `voice` | Current timbre (`zh-CN-XiaoxiaoNeural` or a cloned voice name) |
| `ai_mode` | `local` / `cloud` |
| `ai_cloud_key` / `ai_cloud_model` | Cloud key and model name |
| `ollama_model` | Model name inside ollama, default `qwen2.5:1.5b` |
| `wall_theme` | Background wall; empty = green code wall |
| `usage_on` | Usage column on the right (`false` stops the 2-second `nvidia-smi` polling) |
| `lang` | UI language `zh` / `hant` / `en` / `ja` / `ko` |
| `preload_local` | Preload the local model at startup, default `false` |

---

## FAQ

**Nothing happens on double-click / stuck at splash**
Check `%TEMP%\pet_ask.log` and `%TEMP%\pet_crash.log`; with the installer build, run `启动MOCO.bat` to see the console.

**Panel install hangs on torch**
torch is 2.6 GB and used to crawl at 0.19 MB/s on a single connection — which looks like "nothing happening". v1.1.5 adds a five-source speed test, 16-thread ranges and a 90-second stall guard (measured 15 MB/s). If it still stalls, use the offline pack.

**Crash while typing in another window**
Keep `ime_letters` at `false`. Setting it to `true` walks the UIA tree of the focused edit control across processes and can crash natively in some apps.

**`ResolutionImpossible`**
Recent `opencv-python` wants `numpy>=2`, `f5-tts` on 3.10 wants `numpy<=1.26.4`. Leave opencv out of the cloning chain or pin `numpy==1.26.4`.

**Port already in use**
`11434` (local brain / ollama) and `11435` (voice cloning) — stop the owning process or change the port.

**Two copies on one PC?**
No. A singleton lock plus a window-title check; add `--allow-dup` to force a second one.

---

## Command line

```bat
python pet.py [--slot girl|boy] [--pos left|right] [--allow-dup] [--preview <image>]
```

`--preview` renders only — no window, no services — handy for checking artwork and mouth placement.

---

## Building the packages

```bat
:: 1. folder build
.venv\Scripts\python.exe -m PyInstaller MOCO_112.spec --noconfirm --distpath dist_113 --workpath build_113

:: 2. installer (Inno Setup 6; /DMyOut sets the file name — must be MOCOAI_v1.1.6 for releases)
ISCC.exe /DMyOut=MOCOAI_v1.1.6 installer\MOCO_1.1.2_final.iss

:: 3. single file
.venv\Scripts\python.exe -m PyInstaller MOCO_113_onefile.spec --noconfirm --distpath dist_onefile
```

Keep the version in three places in sync: `APP_VERSION` in `pet.py`, `installer\version_info.txt`, and `MyVer` in the iss.

---

## Licence

MIT, see [LICENSE](LICENSE).

Third-party projects:

- [F5-TTS](https://github.com/SWivid/F5-TTS) (MIT) — voice cloning
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) — speech recognition
- [edge-tts](https://github.com/rany2/edge-tts) (GPL-3.0) — online voices
- [Qt for Python / PySide6](https://doc.qt.io/qtforpython/) (LGPL-3.0)
- [ollama](https://github.com/ollama/ollama) (MIT) — local LLM

No model weights are included; character art folders are placeholders. **The offline voice pack is included** (`voice_pack/`, `voice_local/`; `voice_offline.zip` in the web-upload build), so sound works offline.

---

## Notes

This started as a personal desktop pet on one laptop; the code style favours "runs, easy to change". Issues and PRs are welcome — new characters, new actions, other TTS engines.
