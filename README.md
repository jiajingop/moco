# moco
mocoai
# MOCO Desktop Pet v1.0 — Release Notes

> What changed in v1.0, where the three deliverables live, how to install, how to publish on GitHub, and how to run from source.

---

## 1. What this version is

Version numbers are re-based: **1.0 externally, 1.0 internally** (`APP_VERSION = "1.0"` in `pet.py`; the exe's file properties read `1.0.0.0`).

The earlier 1.2 / 1.3 builds were internal trials. All of their content is folded into this release; they are no longer shipped separately.

The code is the single source tree under `E:\Comfy-Desktop\gongJu\desktop_pet` — no side branch.

---

## 2. What changed

### 2.1 Right-click menu rebuilt

The first level went from thirty-odd flat items to **11**:

```
Say hello (test lip sync)
Read aloud ▸
Voice & lip sync ▸
Appearance ▸
Actions & hotkeys ▸
AI chat ▸
Chat assistants (WeChat/QQ) ▸
Environment & models ▸
Startup & system ▸
Exit
```

Second levels are grouped instead of being one long column:

- **Voice & lip sync** → voice (which one is in use) / key-click sound / lip-sync sensitivity, plus five toggles (hands follow typing, raised-hand amount, tap once to preview, floating letters follow the real keyboard, letters rise from keycaps)
- **AI chat** → the three common actions + which brain / listen to me / which local model / connection settings
- **Environment & models** → panel entry, preload toggle, start / restart / stop the local model

### 2.2 Character picker folded into Appearance

- The first row is now fixed grey text `● My artwork (current character)` — a label only
- The two "use my own artwork…" / "use an open-mouth artwork…" file pickers are gone
- To change the character, **drag an image onto the pet**, or switch from "Another character (N)"

"Back to my artwork", "Fix lips: align the mouth", and "Open character folder…" remain.

### 2.3 Two actions removed

`Typing` and `Angry typing` are retired in all three places at once: not listed in the menu, not listed in the rebind dialog, and the hotkeys no longer respond (numpad 1 and 2 do nothing).

> Not to be confused with the "hands follow typing" toggle under Voice & lip sync — that one makes the hands move while you type and is unrelated to the removed actions.

### 2.4 Danmaku assistant folded into Chat assistants, greyed out

`Danmaku assistant (not tested yet, disabled)` now lives as a submenu under Chat assistants (WeChat/QQ) and the whole group is greyed out and unclickable. Its existing toggles, region selection, and scan interval are still there, ready to be re-enabled once it is tested.

"Speech bubble while answering" was promoted to the Chat assistants level and can be toggled normally.

### 2.5 The real cause of the startup hang, fixed

The root cause was not the clone engine — it was **the tray menu running `ollama list` during construction**:

```
window ctor → build_tray() → menu() → ollama_list() → subprocess.run(["ollama","list"], timeout=3)
```

While ollama is busy loading a model it does not answer, and on Windows the timeout still hangs on the read pipe, so the main thread waits indefinitely. That is the "stuck on the splash screen with ollama spawned in Task Manager" symptom.

Three fixes:

1. The tray menu is now **built on demand, on right-click** (`on_tray`); construction never touches the menu
2. `ollama_list()` runs on a background thread, the main thread waits at most 3 seconds, plus a 60-second result cache
3. `rebuild_tray()` no longer calls `setContextMenu(menu())` again

Measured: `window constructed 0.70s`, `window shown (total startup 0.7 s)`.

Also fixed `%TEMP%\pet_hang.log` being undeletable (the handle was never closed and Windows refuses to delete an open file). On a successful start it now calls `close()` then `unlink()`.

### 2.6 Clone engine fixed in the source build

`_find_weights()` was rewritten. In the HuggingFace cache the weights sit at `snapshots/<hash>/F5TTS_v1_Base/*.safetensors` — three to four levels deep. An earlier speed optimisation narrowed the search to two levels, so an already-installed engine was reported as `none` and every launch offered to "install the clone engine" — which the user saw as "can't download, can't repair, can't use".

Narrow directories named `models` / `ckpts` / `checkpoints` / `F5TTS_v1_Base` and everything under `snapshots/*` may now be walked recursively; other directories are still only probed two or three levels deep, so there is no full-tree scan.

Measured: `engine_state = ready` (0.002 s); `/health` returns `{"ok": true, "ref": true}`; POST synthesis returns HTTP 200 in 2.1 s for a 132 KB wav; the pet speaks through `voice=master` normally.

### 2.7 Local model is not preloaded by default

`preload_local` defaults to `false`: startup does not touch ollama and does not load any model. There is a toggle in settings if you want preloading at boot; actually asking a question still warms it up once on demand, regardless of the toggle.

### 2.8 No cloud key means local, always

The "dropdown is on cloud but typing raises an error" case is gone. Cloud is used only when a key is present.

---

## 3. Where the three deliverables are

| Deliverable | Path | Size | Purpose |
|---|---|---|---|
| Installer | `E:\Comfy-Desktop\gongJu\桌面萌宠纯净版\MOCOAI_安装程序_v1.0.exe` | 95.1 MB | Install on this or another Windows PC |
| Installer inside the repo | `E:\Comfy-Desktop\gongJu\MOCO-Desktop-Pet\release\MOCOAI_安装程序_v1.0.exe` | 95.1 MB | Ships with the repo so users skip the Python setup |
| Source archive | `E:\Comfy-Desktop\gongJu\MOCO-Desktop-Pet_v1.0_源码.zip` | ~96 MB | Upload to GitHub (includes the installer under `release/`) |
| Repo directory | `E:\Comfy-Desktop\gongJu\MOCO-Desktop-Pet\` | ~96 MB / 30 files | Ready to `git init` as-is |

The working source tree (the one you develop in) is `E:\Comfy-Desktop\gongJu\desktop_pet`.

---

## 4. Using the installer

1. Double-click `MOCOAI_安装程序_v1.0.exe` and click Next through the wizard
2. **It does not auto-start after installing** — double-click the MOCO icon on the desktop
3. First launch shows the window in about 1 second (no longer 30 s – 1 min)
4. If a model is missing: right-click → Environment & models → Environment & model check, tick what you need, install
5. The finish page has "Read the manual" ticked by default; it opens `使用说明.html` in the install directory — double-click to read, no Markdown app required

The install directory also contains `打开日志.bat`, which opens `%TEMP%\MOCO_LOG.html` (a local HTML log). Check it first when something misbehaves.

---

## 5. Publishing the open-source build to GitHub

### Option A: command line (recommended)

```bat
cd E:\Comfy-Desktop\gongJu\MOCO-Desktop-Pet
git init
git add .
git commit -m "MOCO Desktop Pet v1.0"
git branch -M main
git remote add origin https://github.com/<your-name>/MOCO-Desktop-Pet.git
git push -u origin main
```

Create an empty repository on GitHub first — do not tick README or .gitignore, otherwise you have to pull before pushing.

### Option B: web upload

Unzip `MOCO-Desktop-Pet_v1.0_源码.zip`, then on the new empty repository page click "uploading an existing file" and drag the extracted files in.

### What the repo contains — and what it does not

**Included**: 10 Python modules, 3 requirements files, README, the user manual, CHANGELOG, MIT LICENSE, .gitignore, icon and splash, two .bat launchers, the installer version resources, and **`release/MOCOAI_安装程序_v1.0.exe` (95 MB, ready to use)**.

**Excluded** (blocked by `.gitignore`, will not be committed by accident):

- `.venv`, `models`, `engine`, `dist_exe`, `build`
- `config_girl.json` (contains the API key)
- `voice_samples`, `voices`, `voice_out`, `voice_pack`
- The artwork in `assets_girl` / `assets_lib` (only a placeholder `README.txt` is kept)

So a fresh clone starts as the **built-in vector placeholder head**; drag a PNG onto it to become your own character. The README states this.

> **Size warning**: at 95 MB the installer sits right against GitHub's 100 MB hard per-file limit.
> - `git push` normally succeeds (95 MB < 100 MB), but the repository becomes heavy and every clone pulls ~100 MB.
> - If you later swap in a new installer, or the push fails with `GH001: Large files detected`, switch to **Releases**: repository page → "Releases → Draft a new release", attach the exe there (Release assets allow up to 2 GB per file), and leave a one-line README under `release/` pointing at it.

---

## 6. Running from source

```bat
cd E:\Comfy-Desktop\gongJu\MOCO-Desktop-Pet

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python pet.py --slot girl --pos right
```

Or create the `.venv` once and double-click `启动桌宠.bat`.

Optional components:

```bat
:: Voice cloning (needs an NVIDIA GPU)
pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements-tts.txt
set HF_ENDPOINT=https://hf-mirror.com
python clone_tts.py --serve --port 11435

:: Speech recognition + on-screen OCR
pip install -r requirements-ai.txt

:: Local LLM
ollama pull qwen2.5:1.5b
```

The clone weights (~1.3 GB) download automatically into
`%USERPROFILE%\.cache\huggingface\hub\models--SWivid--F5-TTS` the first time you run `clone_tts.py`.

---

## 7. Troubleshooting first stops

| Symptom | Check here first |
|---|---|
| Nothing happens at launch / it hangs | `%TEMP%\pet_ask.log`, `%TEMP%\pet_crash.log`, `%TEMP%\pet_hang.log` (the last only has content if startup exceeded 25 s) |
| The panel is all red | The panel queries installed packages via `engine\python.exe`; tick "portable Python + pip" first |
| Crashes as soon as you type | Make sure `ime_letters` is `false` (reading the UIA tree across processes causes an access violation) |
| Clone engine says "not downloaded" but it is installed | Run `python -c "import pet; print(pet.engine_state())"` — it should print `ready` |
| No sound | Try a stock voice (Xiaoxiao) first; if that works it is the clone path — test port `11435` on its own |
| Two instances on one PC | Not allowed — a file lock plus window-title check prevents it; add `--allow-dup` when debugging |

---

## 8. Known limitations

- Windows 10/11 x64 only, Python 3.10 / 3.11 (torch and f5-tts wheels are incomplete on 3.12+)
- `ime_letters` (mirroring the characters you actually type) is off by default: reading input fields across processes crashes natively in some applications — a deliberate trade-off
- The danmaku assistant is untested and greyed out
- The open-source build ships no artwork, no weights, and no offline voice pack; first launch is the placeholder character
- Running the local LLM and voice cloning together is tight on 8 GB VRAM (1–3 GB each)

---

*This document covers v1.0, generated 2026-12-14. The installer, the source archive, and the repo directory contain the same content. After changing code, remember to sync the version in three places: `installer/version_info.txt`, `installer/佳佳桌宠.iss`, and `pet.py:APP_VERSION`.*
