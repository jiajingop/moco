# MOCO Desktop Pet — User Guide (v1.1.5)

> This file: **English** · [简体中文](使用说明.md) · [繁體中文](使用說明_繁體.md) · [日本語](USER_GUIDE_JA.md) · [한국어](USER_GUIDE_KO.md)
> Switch the interface language on the right-click menu row "语言 Language" — no restart needed.

A white-haired girl who lives on your desktop: she reads text aloud, talks, taps along with your keyboard, listens and answers, can speak with **your own voice**, and keeps a small column on her right with usage bars, Wi-Fi, chip and a thermometer.

- Repository: `https://github.com/jiajingop/moco`
- Version: `1.1.5` (2026-12-16)
- Requirements: Windows 10 / 11 64-bit. No Python, no administrator rights.

---

## 1. Pick one package

All three contain the same program. Pick exactly one — do not install two.

| Form | File | Size | For |
|---|---|---|---|
| Installer | `MOCOAI_v1.1.5.exe` | 96 MB | Double-click and done (recommended) |
| Portable folder | `MOCOAI_v1.1.5_目录版.zip` | 122 MB | USB stick, or a PC that forbids registry writes |
| Single file | `MOCOAI_v1.1.5_portable.exe` | 109 MB | Just one exe to carry around |

None of them bundle the optional runtime libraries (torch, voice cloning, OCR, pitch analysis) — see section 3 — and none bundle local chat models; download those from the Environment panel.

---

## 2. Install and first launch

### 2.1 Installer

1. Run `MOCOAI_v1.1.5.exe`, click Next through the wizard (the licence page is the full LICENSE).
2. Default target is `%LOCALAPPDATA%\Programs\MOCO` — **no admin rights needed**; change the drive at the folder step if you want.
3. Choose the shortcuts: Desktop, Start Menu (program / guide / uninstall).
4. Tick "Launch now" — she peeks in from the right edge, says hello, then parks in the bottom-right corner.

Installed size is about **241 MB / 1192 files**.

### 2.2 Portable folder

1. Extract anywhere to get a `MOCOAI\` folder. **Do not use `C:\Program Files`** — it needs admin rights and writing the config will fail.
2. Run `MOCOAI\启动MOCO.bat` or just `MOCOAI.exe`.
3. Uninstall = delete the folder. No registry, no Start Menu entries.

### 2.3 Single file

Just run it. The first launch unpacks itself into `%TEMP%`, so it starts 5–10 s slower; after that it behaves normally.

### 2.4 One instance per PC

A singleton lock lives at `%LOCALAPPDATA%\DesktopPet\pet.lock`. Double-clicking again will not start a second copy, so two copies never fight over the config, the microphone or the ports. For debugging add `--allow-dup`.

### 2.5 Basic controls

| Action | Result |
|---|---|
| Hold left button and drag | Move her (position is remembered) |
| Mouse wheel | Scale |
| Right-click her / the tray icon | The same menu |
| Double-click her | Open the chat window |
| Numpad `.` | Toggle the chat window (same as the menu row) |
| Tray icon → Exit | Clean exit, settings saved |

---

## 3. Installing the runtime libraries (the important part)

The pet runs out of the box: artwork, lip-sync, keyboard tapping, menu, background wall, thermometer, offline reading. You only need the extra libraries for **the chat LLM, voice cloning and OCR**.

### 3.1 Recommended: the offline dependency pack (3.25 GB, one shot)

1. Download `MOCO_v1.1.5_离线依赖包.zip` (Quark drive).
2. Extract it **inside the `MOCOAI\` folder**; the folder may be named `yilai` or `moco_offline`.
3. Run `MOCOAI\一键安装依赖.bat`.

What it does:

- Locates `MOCOAI.exe` and stops a running instance;
- Compares against `wheels_manifest.txt` (189 packages) and **skips what is already installed**;
- **Downloads missing wheels in parallel** (Aliyun / Tsinghua / Tencent / upstream, rotating on failure);
- **Installs small packages in parallel** (4 lanes by default, `set MOCO_WORKERS=8` for more);
- **Installs torch / torchaudio last, on their own**;
- Bootstraps pip for the portable Python when the engine folder is empty.

Do not close the window while it runs. If it is interrupted, just run it again — installed packages are skipped.

### 3.2 Panel install: right-click → 环境 (Environment) → one-click install

The panel installs 9 items in order: portable Python first, the middle items three at a time (pip calls queue up so they never collide), **torch last**.

torch is a 2.6 GB download, and v1.1.5 rewrote this path:

- Five sources (upstream, upstream R2, SJTU mirror, Aliyun, Tsinghua) are **speed-tested** with a 2 MB probe and ranked;
- The fastest one is used with **16 parallel range requests** and resumable state (`.part` + `.state`);
- **No progress for 90 seconds aborts automatically** instead of hanging forever;
- Finished wheels are cached in `_whl_cache` and installed with `--no-index`, so nothing is fetched twice;
- A machine that already has the CUDA build of torch is skipped;
- Fallbacks: a direct pip attempt, then the CPU build.

> Measured: the SJTU mirror holds **15 MB/s** with 16 threads — 2.6 GB in about 3 minutes. If the panel sits at 100–200 KB/s, the source is bad; use the offline pack from 3.1 instead.

### 3.3 Stopping an install

The panel's Stop button now kills every pip/download process of that batch (older versions only stopped one and left the rest running).

---

## 4. Right-click menu at a glance

About eleven top-level rows, in this order:

```
Name (MOCO)
Her picture (five styles; click one to switch)
Background wall ◀ theme 80% ▶
Menu skin ◀ skin 72% ▶
────
Voice & lips ▸
────
Picture in menu · Always on top · Fixed position · Thermometer   ← four one-click toggles
────
Green code wall
────
AI chat ▸
Chat helper (WeChat/QQ)  OFF | Settings ▸   <- one row split in two: left = switch (off by default), right = settings (locked while off)
Start with Windows
AI chat window (numpad .)
Environment
Local | OLLAMA        Online
Language
Version v1.1.5
────
Exit
```

The first four rows are pinned to the top and never reorder; "Local | OLLAMA", "Online", "Language" and "Version" are fixed too. Everything else can be dragged up and down; if you scramble it, "restore menu order" appears at the bottom.

Common entries:

- **Rename**: click the top row, it turns into an input box; press Enter. The name propagates to the menu, the chat window title and her signature.
- **Change style**: click any of the side thumbnails in the picture row — the library rotates and the pet on screen switches instantly. The small folder at the bottom-left of the card opens `assets_lib`.
- **Background wall**: the default is the green code wall; snow, plum, sakura, ginkgo, hearth, lanterns, fireflies, meteors, rime and drizzle must be picked manually, and "no wall" is an option.
- **Menu skin / opacity**: two sliders, live preview.
- **Toggles**: picture in menu / always on top / fixed position / thermometer — click to toggle.

### 4.1 Local | OLLAMA and Online

"Local" is three cells: the left one drives the built-in Qwen brain, the right one drives ollama, the middle one is the master switch (red whenever either side is on; one click turns both off). Port 11434 fits only one of them — starting one evicts the other, and the evicted half flips to "off" on its own.

"Online" needs **two clicks**: the first lights it amber with "confirm?" and a hint; a second click in the same direction within 2.5 s actually switches it. Going offline also stops cloud models, online voices, weather and update checks.

### 4.2 Language

One row: `◀ 日本語 한국어 [中文] 繁體中文 English ▶`. The middle entry is current; the arrows rotate, or click a side name directly. The five languages wrap around and apply immediately without a restart. Only the interface strings change — your own data (character names, voice names, model names, `.bat` file names) stays as-is.

### 4.3 Version and auto-update (important)

The "Version" row shows a **red dot = no update** normally; it is green and clickable only when a downloadable build really exists.

How the update check works:

1. When online it calls `releases?per_page=30` once and looks at the next 4 versions;
2. To decide whether a version has a build it asks `releases/tags/<version>` first, then **falls back to the legacy `1.1.3` folder** and looks for an exe whose name contains `v<version>`;
3. A green click downloads `releases/download/<version>/MOCOAI_v<version>.exe` (tag name = version);, automatically prefixed with the `ghfast.top` / `gh-proxy.com` / `ghproxy.net` mirrors when the direct link is slow.

> **Publishing rule**: from 1.1.5 on, **one tag per version, tag name = version number** (e.g. `1.1.5`), holding `MOCOAI_v<version>.exe` and `MOCOAI_v<version>_test.exe`. The old `1.1.1` folder has been renamed to `1.1.3` (it still carries the 1.1.0 / 1.1.1 / 1.1.3 builds) — **never delete or rename it again**, legacy direct links depend on it. The updater asks `releases/tags/<version>` first and only falls back to `UPDATE_FOLDER_LOCK = "1.1.3"`.

---

## 5. Chatting

### 5.1 Three ways to ask

| Situation | Use | Notes |
|---|---|---|
| Offline, nothing leaves the PC | Local / OLLAMA on | Local qwen2.5:1.5b, about 1.5 GB of VRAM |
| Best answers | Online on + a cloud model | Needs your own API key (`AI chat → Connection & settings`) |
| Just a greeting / read something | Neither | Double-click her and talk |

All three use the same chat window: numpad `.` or the "AI chat window" menu row, Enter to send.

### 5.2 Bottom bar

Model tier (local / cloud), the **Online toggle**, and Send. The toggle spells out its state — "Online" when connected, "Offline" when not. While offline the first click only arms it (amber, "click again"); the second click connects. While online a single click disconnects, because disconnecting is the safe direction.

### 5.3 Two speaking modes

- **Murmur**: quiet thinking-out-loud while the model is still generating;
- **Full answer**: read out once the answer is final, with lip-sync.

Offline still has a voice: local voice pack first (every sentence she has said is cached), then the local cloning engine, then the Windows system voice (picked by language when one is installed).

---

## 6. Voice and lips

Under "Voice & lips ▸":

- **Official online voices in five languages** (new in v1.1.5): Simplified Chinese 5 (Xiaoxiao, Yunxi, Xiaoyi (default), Yunjian, Liaoning Xiaobei), Traditional Chinese 3 (HsiaoChen, YunJhe, HsiaoYu), English 4 (Aria, Guy, Jenny, Ryan), Japanese 2 (Nanami, Keita), Korean 2 (SunHi, InJoon). Microsoft edge synthesis — instant, no VRAM, needs the network.
- **Voice follows the language (on by default)**: what matters is the language of *the sentence itself* — Chinese text uses a Chinese voice, English an English one, Japanese a Japanese one; with the Traditional Chinese UI, Han text switches to the Taiwan voice. Each group header shows which voice is currently in use. Turn the switch off to lock the voice you ticked; every language remembers its own last pick.
- **Save official voices locally**: one click synthesises a reference sample per voice into `voice_local/<voice>/` (each language uses its own reference script). Afterwards those timbres work offline for any sentence, synthesised on the spot by the local cloning engine.
- **Lip-sync**: follows playback progress; nothing to configure.
- **Microphone lip-sync**: after you allow the microphone she moves her lips to your volume, processed locally only.

### 6.1 Voice cloning (speak with your own voice)

Requires the extra libraries (all in the offline pack: faster-whisper, ctranslate2, …).

1. Right-click → AI chat → Voice cloning; the first run offers to install the engine;
2. **Record on the spot** (recommended): read the script for 12 seconds — most accurate;
3. Or use an existing recording (needs ffmpeg; you get a prompt if it is missing);
4. The cloning service listens on port 11435 and shares the same `.venv`.

Voices live in `voices/<name>/` (`ref.wav` + `ref.txt`) — copy that folder to move them.

---

## 7. Environment panel (right-click → 环境)

| Area | Contents |
|---|---|
| Top | Download speed, latency, current online state |
| List | The 9 dependencies with per-item state and log |
| Toolbar | Check / Stop / Install all / One-click BAT / Delete models / Install selection / Online for deps |
| Models | Local models (whisper / Qwen / DeepSeek) downloaded on demand, deletable one by one |

Model downloads go through hf-mirror; finished models live in `models/`. Remove them from the panel, not by hand.

---

## 8. Config file and command line

`config_girl.json` sits next to the program; restart to apply. The usual keys:

| Key | Default | Meaning |
|---|---|---|
| `character` | `桌宠_03_少女` | Current character |
| `wall_theme` | `""` | Background wall theme; empty = green code wall |
| `wall_alpha` | `0.62` | Wall opacity |
| `menu_skin` | `dusk` | Menu skin |
| `menu_alpha` | `0.47` | Menu opacity |
| `usage_on` | `true` | The usage column (set `false` to stop polling `nvidia-smi` every 2 s) |
| `lang` | `zh` | UI language: `zh` / `hant` / `en` / `ja` / `ko` |
| `ai_name` | `MOCO` | Her name |
| `ollama_model` | `qwen2.5:1.5b` | Model used by ollama |
| `preload_local` | `false` | Preload the local model at startup |

Back up three things: `config_girl.json`, `assets_lib`, `voices`.

Command line:

```
MOCOAI.exe --slot girl --pos right     # normal start (bottom-right)
MOCOAI.exe --allow-dup                 # allow a second instance (debug)
MOCOAI.exe --reset-config              # reset settings
```

---

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| Nothing happens on double-click / it flashes and exits | Run `启动MOCO.bat` and read the console; usually a missing VC++ runtime or antivirus blocking the unpack |
| Panel install hangs on one step | Stop it and use the offline pack (3.1); install torch separately |
| torch pinned at 100 KB/s | Bad source — use the offline pack; the panel re-tests sources on the next run |
| Update check never leaves the red dot | Make sure the tag folder for that version really holds `MOCOAI_v<version>.exe`, and that Online is on. The red dot is clickable now and forces a re-check |
| No sound | Check whether you are offline without local voices saved, and whether `voice_local` has the timbre |
| Menu text looks doubled | Switch the menu skin and back; if it persists delete the `menu_*` keys in `config_girl.json` |
| Clicking the guide says "cannot execute file" | Your system has no .md association — open the md in Notepad from the program folder |
| VRAM exhausted | Turn off Local / OLLAMA (master switch), and stop the cloning service separately |

---

## 10. Uninstall and migrate

- **Installer build**: Settings → Apps → MOCO → Uninstall. It asks whether to delete config and artwork too: yes = wipe, no = keep the config, so a reinstall is the same girl.
- **Portable / single file**: delete the folder or the exe, then clear `%LOCALAPPDATA%\DesktopPet` and `%TEMP%\_MEI*`.
- **Moving to another PC**: install, copy `config_girl.json`, `assets_lib` and `voices` across, then extract the offline pack again if you need chat/cloning.

---

## 11. Folder layout (installed)

```
MOCOAI\
├─ MOCOAI.exe                main program
├─ 启动MOCO.bat              launcher
├─ 一键安装依赖.bat          offline dependency dispatcher
├─ runtime\                  portable Python 3.10
├─ _internal\                internal files — do not edit
├─ assets_lib\               character library (16 characters)
├─ voice_pack\               bundled voice lines
├─ voice_local\              local references for the official voices (5 languages)
├─ voices\                   your cloned voices
├─ models\                   local chat / transcription models
├─ config_girl.json          all settings
├─ 使用说明.md · 使用說明_繁體.md · USER_GUIDE_EN.md · USER_GUIDE_JA.md · USER_GUIDE_KO.md
└─ docs_assets\              guide images
```

---

## 12. What changed in v1.1.5

Three things: **all five UI languages finished**, **speech now speaks all five languages**, and **a batch of long-standing bugs fixed**.

- **Languages**: English / 日本語 / 한국어 now cover what was still hard-coded Chinese - menus, split rows, On/Off labels, 26 tooltips, the environment & models panel, the chat window, skin and back-wall theme names, and 57 leftover strings in lip-sync calibration, character dressing, the recorder, the updater and the AI clipboard. 繁體中文 follows automatically. A language switch applies immediately, even to windows that are already open.
- **Speech in five languages**: the voice menu is grouped by 简中 / 繁體 / English / 日本語 / 한국어 with 16 official voices. "Voice follows the language" is on by default - the language of the sentence itself decides the timbre (not the UI language), and with the Traditional Chinese UI Han text uses the Taiwan voice. Turn it off to lock one voice; each language keeps its own pick. "Save official voices locally" now covers all 16, and the offline fallback picks a matching Windows voice per language.
- **Fixed**:
  - The environment panel stayed Chinese whatever language you picked. Root cause: it did `import pet`, which re-ran the whole app and handed back a second copy stuck on the default language; the panel now asks the module that is actually running.
  - "Clicking the chat assistant does nothing": the settings menu used to land off-screen or under the always-on-top pet; it is now clamped into the screen, forced on top and steps aside from the pet.
  - "The chat assistant won't stay lit": when WeChat/QQ was not open it silently flipped the switch back off. Now it stays on and waits - the window is polled every 3 seconds and picked up as soon as it appears, with a toast telling you so.
  - A crash on exit when lip-sync was off (`meter` was empty) - null-guarded.
  - The unfinished "Danmaku assistant" entry is **gone for good** - menu, code, config keys and translations all removed.
- **Chat assistant is one row split in two: left half is the switch, off by default**: the row reads `Chat assistant (WeChat/QQ)  OFF | Settings ▸`. Click the left half to toggle; while off it never touches your chat window, while on the left half gets a running marquee. **While off the right half is locked** and switching off also resets the items inside (auto-reply, signature, recognition box, bubble). Everything detailed (recognition box, which app to watch, auto-reply, signature, auto-close delay) lives under `Settings ▸`; `which app to watch` and `auto-close delay` are preferences and survive a switch-off.
- **Two more apps**: `which app to watch` now lists 6 - WeChat / QQ / DingTalk / Feishu / **Telegram** / **WhatsApp** - each with its own crop ratio (Telegram and WhatsApp keep roughly a third for the chat list). Text is still read off the screen, so English and Japanese chats work, and sending is still Enter.

- **The AI clipboard is also one row split in two** (inside `AI chat`): the left half is the master switch, **off by default** - while it is off the clipboard is never read at all and the items below (auto-translate foreign clipboard, translate now, select-to-translate, speak the result, same-language to AI) are greyed out and dead. After switching it on, each item still has to be ticked again. Saved originals and translations live in the `AI剪切板\` folder next to the program (one txt per day).
Earlier release notes (torch download, stop button, offline dependency pack) are kept in `CHANGELOG.md`.
