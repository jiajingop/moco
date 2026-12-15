# MOCO Desktop Pet — Complete Guide

> Guides: [简体中文](USER_GUIDE_zh.md) · [繁體中文](USER_GUIDE_zh-Hant.md) · **English** (this file) · [日本語](USER_GUIDE_JA.md) · [한국어](USER_GUIDE_KO.md).

A little girl who lives on your desktop: she reads text aloud, talks, taps along when you type, listens and answers, speaks in **your own voice**, and hangs a small transparent thermometer in the corner.

- Repo root: this folder
- Main program: `pet.py` (single file, one character only)
- Last updated: 2026-12-14

Interface languages: **中文 / 繁體中文 / English / 日本語 / 한국어** — right-click → `Language`. See §4.10.

---

## 1. Five-minute start

1. Double-click **`install.bat`** (install.bat in the ASCII-name build) — creates `.venv`, installs core dependencies, and asks whether you want the local LLM and voice cloning (both can be skipped; add them later).
2. Double-click **`run.bat`** (run.bat) — she peeks in from the right edge, says hello, then settles in the bottom-right corner.
3. **Right-click her** for everything; **drag with the left button** to move; **scroll** to resize.
4. To make her speak in your voice: right-click → Voice & lip sync → Voice → Record a sample now (read the 12-second script).

Nothing outside a Python environment is required. ffmpeg is only used by "clone from an audio file" and "play an audio file"; she tells you if it is missing.

---

## 2. Directory layout

```
MOCO-Desktop-Pet/
├─ pet.py                  main program (UI, animation, lip sync, menus)
├─ ai_brain.py             local brain (OpenAI-compatible proxy, port 11434)
├─ clone_tts.py            voice cloning service (F5-TTS, port 11435)
├─ chat_helper.py          Win32 layer for reading / sending chat messages
├─ env_check.py            environment & model panel
├─ download_model.py       model downloader (via hf-mirror)
├─ typing_watch.py         global keyboard listener (floating letters, key sounds)
├─ asr_once.py             one-shot speech recognition
├─ gen_voice_pack.py       offline voice pack generator
│
├─ install.bat            set up the environment (run this first)
├─ run.bat            start her
├─ 启动AI大脑.bat          run the local LLM service alone
├─ 下载AI模型.bat          download a local chat model
├─ 安装我的声音.bat        install F5-TTS voice cloning (~3 GB)
├─ 启动我的声音.bat        run the cloning service alone
├─ 停止AI大脑.bat / 停止我的声音.bat
│
├─ config.example.json     settings template
├─ assets_girl/            artwork (closed mouth + open mouth, transparent PNG)
├─ voices/                 your cloned voices: voices/<name>/ref.wav + ref.txt
├─ voice_samples/          "my voice" sample pool + master_ref.wav (auto-built)
├─ voice_out/              cloned preview wavs (safe to delete)
├─ voice/                  edge-tts playback cache (safe to delete)
├─ models/                 local models: whisper / Qwen / DeepSeek
├─ .venv/                  the single virtualenv for pet, cloning and the brain
└─ USER_GUIDE_zh.md · USER_GUIDE_zh-Hant.md · USER_GUIDE_EN.md · USER_GUIDE_JA.md · USER_GUIDE_KO.md
```

**One environment only**: `.venv`. An older second venv for TTS was merged in, saving ~1.4 GB.

---

## 3. Start and exit

**Start**: double-click `run.bat`, which is equivalent to

```
.venv\Scripts\pythonw.exe pet.py --slot girl --pos right
```

**One instance only**: a lock file (`.pet_girl.lock`) prevents a second copy, so two pets never fight over `config_girl.json`, the microphone, or the ports. For debugging, add `--allow-dup`.

**Exit**: right-click → Exit, or right-click the tray icon.

**Start with Windows**: right-click → Start with Windows (writes `HKCU\...\Run\DesktopPet`).

**Is she running?** Look for the small avatar in the system tray.

---

## 4. The right-click menu (v1.0 layout)

v1.0 collapsed a flat list of thirty-odd items into 11 top-level entries, grouping related things one level down. If you cannot find something, think about which group it belongs to.

> Say hi / Read aloud ▸ / Voice & lip sync ▸ / Appearance ▸ / Actions & hotkeys ▸ / AI chat ▸ / Chat assistants ▸ / Environment & models ▸ / Startup & system ▸ / Language ▸ / Exit

The tray icon and the pet itself open the same menu.

### 4.1 Say hi (test lip sync)

Speaks a fixed greeting and cycles the mouth once. The fastest way to verify a new artwork or a mouth recalibration.

### 4.2 Read aloud ▸

| Item | What it does |
|---|---|
| Read text… | Type something in a dialog; she reads it with lip sync |
| Read clipboard | Reads whatever you just copied |
| Read selected text (Numpad 3) | Select text in any app, press Numpad 3 |
| Play audio file… | Play a wav/mp3; lips follow the volume envelope |

### 4.3 Voice & lip sync ▸

**Voice (in use: …)** — the title shows the current voice, no need to expand. Inside, top to bottom:

- **Five online voices**: Xiaoxiao (female, gentle), Yunxi (male, natural), Xiaoyi (female, youthful), Yunjian (male, calm), Liaoning Xiaobei (female, northeastern accent). Powered by Microsoft edge-tts: no VRAM, instant, needs a network connection.
- **Clone engine status line**:
  - `✅ Clone engine F5-TTS: installed` (grey, not clickable)
  - `⚠ weights present, runtime missing` (click to pip-install the packages)
  - `⬇ not downloaded (~1.3 GB, click to install)`
- **🗣 Use my voice (N s sample)** — built from `voice_samples` + `master_ref.wav`
- **🗣 each cloned voice** — one entry per name in `voices/`, click to switch instantly
- **Empty slots** — grey `＋ Slot N`, a reminder the list has room for many
- **🎙 Record a sample now (12 s)…** — see §8
- **➕ Clone a voice from a recording…** — pick an existing wav/mp3, name it, clone
- **✏ Rename a cloned voice** / **🗑 Delete a cloned voice** / **📂 Open the cloned-voice folder**
- **Rebuild my reference audio** / **Clear my voice samples**
- **Speech rate (now +8%, drag the slider)…** — opens a small 320×96 slider, range **−50 % to +80 %**: left is slower, right is faster, 0 % is natural. The label shows the live value and the next sentence uses it immediately. **Double-click the panel to close and save** (same as Size and Menu opacity). Stored as `rate` in `config_girl.json`.

**Key sound ▸** — Off / Mechanical blue (clicky) / Mechanical red (thocky) / Membrane (soft) / Typewriter (metallic) / Wooden (soft thud) / **Piano (pitch follows the key)**, plus **Volume…** (master level for every key sound) and **Piano volume…** (piano only, default **0.30** = 30 % of the original, so the long notes stay gentle). **Instant response (sound on key-down)** is on by default: every key fires immediately, nothing is queued or merged; switch it off for a 60 ms smoothing pass that merges rapid repeats. Only plays while she is tapping along.

Piano is chromatic: `a` = C4, `b` = C♯4 and so on upward; Chinese characters take their pitch from the code point, so ordinary typing becomes a melody instead of one repeated note. If the piano is still too loud, drop Piano volume to 0.15; if too quiet, raise it to 0.6 — the new level is played back immediately.

**Lip sensitivity ▸** — Lips follow my voice (mic) / **Lip sync (Numpad 0, off by default)** / Low (subtle) · Medium · High (exaggerated) / Box the mouth (for misaligned art) / Click the mouth (rough align).

> **The microphone is off by default.** The app does not open the mic until you ask for it; the mouth then only follows loopback audio (i.e. when the PC itself plays sound). To have her lip-sync to your voice, **tap Numpad 0** (or tick that menu item): from then on the mic is used **only to compute the mouth** — it opens and closes, but nothing is recorded, saved or uploaded. Tap Numpad 0 again to stop, and the capture thread exits immediately.
>
> Numpad 0 never types "0" into your document, floats a letter or plays a click (the whole numpad row is reserved for shortcuts). Voice chat (Numpad .) is a separate path: it records only while you hold/press it, then transcribes and stops.

> **No mic capture while typing** (on by default, same submenu): from the moment you press a key, the next second of microphone samples is **discarded** — it never enters the recording buffer, never lifts the mouth and never feeds the level meter. So keystrokes can't be recorded and she won't lip-sync to her own clicks. The microphone stream itself stays open (stopping and restarting capture crashes on Windows); only those samples are ignored. Switch it off if you want her listening at all times.

Six toggles sit below this group:

- Hands follow typing
- Hand lift amount…
- Tap once (self-test)
- Letters follow the real keyboard (what you type floats above her head)
- Letters rise from keycaps
- **Letters become music notes (♪ ♫)** — instead of the letter, a note floats up; size, colour and tilt vary, and the glyph (♪ ♫ ♬ ♩) is picked from the key's pitch so it matches the piano sound. Best paired with Piano; off by default.

### 4.4 Appearance ▸

The first line is grey **● My artwork (which one is in use)** — a label, not clickable.

| Item | Notes |
|---|---|
| Back to my artwork | Switch from another character back to your own art |
| Fix lips: align the mouth | Recalibrate when the mouth is off |
| Another character (N saved…) ▸ | Every character dropped in; click to switch |
| Open character folder… | Opens `assets_lib` for manual add/delete |
| Size (now X%, drag the slider)… | Stepless 10 %–190 %, live preview, remembered on release; scrolling over her also works (disabled when position is locked) |
| Menu opacity (now X%, drag the slider)… | How translucent the menu itself is |
| Always on top | Stays above other windows |
| 🔒 Lock position (no dragging) | Prevents accidental moves |
| Thermometer (pinned to the corner) | Show / hide |
| Green code rain (behind the pet) | Matrix-style background |
| 　└ Scroll model thoughts onto the wall | Only meaningful with the wall on |

**Note**: v1.0 removed the "use my own artwork…" and "use an open-mouth artwork…" file pickers. To change the character, **drag an image onto the pet** — she removes the background, locates the mouth and keyboard, saves it as a new character, and switches to it.

The chosen character is stored as `character` in `config_girl.json`, so **the next launch starts with it straight away** — no flash of the default artwork, no silent revert. It only falls back to the built-in artwork if that character folder has been deleted.

Artwork guidelines: **portrait, around 1400×1670, PNG, chibi three-head proportions, white hair, sitting sideways on a small wooden stool, a small desk with a white keyboard in front, both hands resting on the keys, flat or transparent background, one character only.** Supplying two images (closed mouth + slightly open) gives much better lip sync — the first is treated as closed, the second as open.

### 4.5 Actions & hotkeys ▸

Two actions and two management items:

- Read selected text (Numpad 3)
- Voice chat (Numpad .)
- Rebind keys…
- Stop current action

`Typing` and `Angry typing` were retired in v1.0: absent from the menu, absent from the rebind dialog, and the hotkeys no longer respond (Numpad 1 and 2 do nothing). The hands-follow-typing animation is the toggle under Voice & lip sync and is unaffected.

### 4.6 AI chat ▸

The top three items cover daily use:

| Item | Notes |
|---|---|
| Talk to it (Numpad .) | Press to start recording; 2 s of silence sends it; press `.` again to send immediately |
| Chat window (type, stays open)… | A persistent chat box; Enter sends; history is kept |
| Speak the answer | Whether replies are read aloud |

Four groups follow:

- **Which brain ▸**: Local model (offline, free) / Cloud model… (enter a key; a signup link is inside) / grey "Now: glm-4-flash-250414". **Without a key the app always uses the local model** — it never shows cloud selected and then errors out when you type.
- **Hearing ▸**: Hold to talk, release to stop / Mute the system while recording (so BGM and videos stay out) / Record length (3·5·8·10·15 s) / Type-ask: end with `\`, `、` or `|` for a spoken reply / Mirror what I actually type (reads the input box instead of pinyin) / Auto-select the input box when pinyin is detected / Auto-translate foreign speech / Foreign speech: read the translation only.
- **Which local model ▸**: Qwen2.5-1.5B-Instruct (default) / DeepSeek-R1 distill 1.5B (thinks first, wordier) / Large models (14B, 32B available in ollama) / No ollama (use the built-in brain) / What's the current status.
- **Connection & settings ▸**: Service URL… (default `http://127.0.0.1:11434`) / Give it a name… (default MOCO) / Test connection / Clear conversation memory / grey hint "Step 1: run 启动AI大脑.bat manually".

### 4.7 Chat assistants (WeChat/QQ) ▸

Watches a chat window and drafts a reply when a message arrives (by default it asks you first; it does not auto-send).

- Watch the chat window, reply on new messages
- Show the detection box (green = what she is looking at)
- Manually box the region / Clear the manual box
- Which app ▸: Auto-detect / WeChat / QQ / DingTalk / Feishu / Telegram
- Auto-reply (send without asking); Mention "owner away" when auto-replying
- Append "`--MOCO`" (signature) to replies
- Close the window after replying…, Take a look now (test)
- Speech bubble at the mouth
- **Danmaku assistant (untested, disabled) ▸** — the whole entry is grey and unclickable. It contains the screen-reading danmaku feature set (toggles, region, scan interval, question-only filter, recognize once, thank gifters, pending queue). It will be enabled once tested.

### 4.8 Startup & system ▸

| Item | Notes |
|---|---|
| Start with Windows | Autostart |
| Peek in from the right on startup | Intro animation |
| Replay the intro animation | Watch it again |
| Status: capturing (volume 0.xxx) | Live mic level — use this to debug "she doesn't hear me" |

### 4.9 Environment & models ▸

| Item | What it does |
|---|---|
| Environment & model check (install / diagnose) | Opens the big panel — see §9 |
| Preload the local model at startup (~1–2 GB VRAM, off) | **Off by default.** When off, startup never touches ollama or loads a model. Ticking it pre-loads in the background at boot. Asking an actual question still warms the model on demand, regardless of this switch |
| Start the local model (launch ollama, then load) | With ollama: runs `ollama serve`, then loads the model (keep_alive 30 min). Without ollama: starts the bundled `ai_brain.py` on 11434, waiting up to 120 s |
| Restart the local model | Kills whatever holds 11434 and all `ollama.exe`, waits 1.8 s, restarts — use when VRAM is not released or after switching models |
| Stop the local model (frees memory, closes ollama) | Kills the 11434 listener, `ollama.exe` and `ollama_llama_server.exe`; toasts "memory freed (N processes)" |

Conventions:

- **Starting always clears the old one first**, so the same model is never loaded twice and doubles VRAM use.
- ollama and the built-in brain **both bind 11434**, so only one can run. ollama wins when installed; `ollama_model` in `config_girl.json` (default `qwen2.5:1.5b`) is the model name passed to it.
- The voice cloning service (11435) is **not** touched by this group — stop it separately to free VRAM (see §8.6).

### 4.10 Language ▸

Five interface languages, **Chinese by default**:

| Item | Effect |
|---|---|
| 中文 | Simplified Chinese UI (default) |
| 繁體中文 | Traditional Chinese UI (every sentence converted on the fly, e.g. 设置 → 設置) |
| English | English menus |
| 日本語 | Japanese menus |
| 한국어 | Korean menus |

Click to switch; the current one is checked. **No restart needed** — the next right-click opens the menu in the new language, including all top-level and nested entries and the tray tooltip.

The choice is stored in `config_girl.json` as `lang` (`zh` / `hant` / `en` / `ja` / `ko`) and reapplied at startup.

> Traditional Chinese is produced by **converting each string at runtime**, so the thousands of status messages and assembled items (“Speech rate (now +8 %, drag the slider)…”, “Voice chat (Numpad 1)”) are covered without a second hand-written table. The converter ships inside the app; if it is ever missing, a built-in character table takes over so menus never go blank.
>
> Only **visible UI text** is translated. Character names, cloned-voice names, model names and `.bat` filenames are your own data and stay as-is. Conversation content is unaffected — she answers in whatever language you speak.

### 4.11 Translation and read-aloud (new in this build)

| Item | What it does |
|---|---|
| Auto-translate foreign clipboard text | When you copy text that is not in the interface language (English / Japanese / Korean / Traditional Chinese), it is translated and **spoken aloud** — no popup |
| Select-to-translate (1s) | Drag-select text in **any** app, hold still for 1 second: she presses `Ctrl+C` herself, and if the text is not in the interface language, translates and speaks it. Several selections in a row wait for the last one |
| Speak the translation (no popup) | Checked by default: sound only. Uncheck to get the translate window (source, translation, retranslate / copy / close) |
| Translate clipboard now | Translate whatever is on the clipboard, without language detection |

Spoken translations start with a marker (zh 「译：」, Traditional 「譯：」, English Translation:, Japanese 「訳：」, Korean 「번역:」) so you can tell it is reading a translation. Edit TRANS_PREFIX to change it.

Numbers only, symbols only, or text that cannot be recognised reliably are ignored on purpose. Very long text (over 1500 characters, `clip_trans_max`) is not auto-translated.

### 4.12 Local model switch and memory (new in this build)

Right-click → Environment & models has three entries:

- **Turn on the local model** — starts ollama, then loads the chosen model into VRAM.
- **Turn off the local model (frees memory, closes ollama too)** — unloads models, stops whatever listens on 11434 (built-in brain or ollama), and closes ollama plus the voice-clone service on 11435.
- **Restart the local model** — clean stop, then start again.

Three rules added in this build:

1. **Off means off**: once you turn the local model off by hand, nothing auto-starts it again until you turn it back on; the state survives a restart (`local_off`).
2. **Only one local model at a time**: ollama and the built-in brain never run together. If 11434 is already taken, no second process is launched; switching from the built-in brain to ollama stops the brain first.
3. **Clean exit**: quitting unloads ollama models, stops the brain and the voice-clone service, kills leftover `ai_brain.py` / `clone_tts.py` processes and calls `torch.cuda.empty_cache()` before the app closes (waits at most 8 seconds).

### 4.13 Exit

Closes the pet (the tray icon disappears too).

---

## 5. Talking to her

### Three ways to ask

1. **Hold to talk**: hold Numpad `0`, speak, release — she transcribes, answers, and reads it out.
2. **Chat window**: right-click → Chat window (type, stays open). **Press Enter to send** — no button needed.
3. **Trailing symbol** (the handiest): type anywhere, end the sentence with `\`, `、` or `|` and she treats it as a question and answers by voice.

### Signature rule

Replies carry a signature so you can tell her own words from a cloud model's:

- **Cloud model reply** → `--MOCO 云`
- **Local model / direct tool reply** → `--MOCO`

The signature follows "Give it a name"; renaming updates it. The `--MOCO` appended by chat assistants uses the same switch.

### Why she sometimes goes quiet

Two throttles used to feel like a freeze; both are tuned now:

- **At least 4 s between messages** — prevents microphone and input-box contention. Consecutive questions queue up; nothing is dropped.
- **At most 8 messages per 60 s** — beyond that she pauses and resumes automatically after a minute.
- **Weather questions bypass the model** — "weather", "tomorrow's weather", "Beijing weather" go straight to the weather service, instantly, exempt from both limits.

There is also a **"thinking ping"**: if a reply takes longer than 2 s she first says "I'm thinking, one moment --MOCO" and sends the real answer as a second message. That is not a hang.

---

## 6. Weather

There is no weather menu — just ask:

- `weather` / `today's weather` / `what's the temperature`
- `tomorrow's weather` / `will it rain tomorrow`
- `Beijing weather` / `Guangzhou tomorrow` (naming a city queries that city)

She geolocates via **your public IP** on first run, stores the result in `city`, and sticks with it. If IP and config disagree, the config wins (the log says so).

The answer includes current temperature, feels-like, conditions, today's range, rain probability, and tomorrow's range and rain probability.

---

## 7. Desktop thermometer

A mini transparent thermometer pinned to the pet's **top-right corner**, 38×95 px by default.

**Top to bottom**:

1. Weather icon — sun, cloud, rain drops under a cloud, snowflake, fog bars, or lightning + cloud
2. Current temperature (e.g. `8°`)
3. A vertical scale with the column rising with temperature (−10 °C to 40 °C mapped bottom to top)
4. City name
5. Today's range (e.g. `8~15°`)
6. Tomorrow's range + rain probability (e.g. `明天 8~14 41%`)

**Controls** — right-click the thermometer:

- **Size**: several presets (currently the mini one)
- **Follow the pet**: pin to top-left / bottom-left / top-right / bottom-right, or "don't follow, drag freely"
- **🔒 Lock position**
- **Transparent / dark background**
- **Export PNG…** — export a transparent PNG for use elsewhere
- **Hide thermometer** (re-enable from the pet's menu)

Also:

- **Ctrl + scroll** over it to fine-tune its size (without Ctrl the scroll passes through and changes nothing)
- It **follows the pet**: scaling, moving and locking the pet moves the thermometer with the same corner
- With "🔒 Lock position (no dragging)" ticked, neither can be dragged

The thermometer is a separate transparent window and does not block desktop icons.

---

## 8. Voice cloning (speak in your own voice)

Uses **F5-TTS zero-shot cloning**: ~10 s of clean speech plus the text spoken produces a cloned voice — no training.

### 8.1 First time: install the engine

Right-click → Voice & lip sync → Voice → `⬇ Clone engine F5-TTS: not downloaded (~1.3 GB, click to install)`, or double-click `安装我的声音.bat`.

When done it shows `✅ installed`. This installs the `f5-tts` package, `torch cu128`, and the weights (~1.3 GB, under `C:\Users\<you>\.cache\huggingface\hub\models--SWivid--F5-TTS`).

### 8.2 Record a sample (recommended, most accurate)

Right-click → Voice & lip sync → Voice → **🎙 Record a sample now (12 s)…**:

1. **Name it** (default "我的声音"; pick it later from the voice menu by this name)
2. **Read the script in the box**:

   > 你好呀，我是MOCO。今天天气不错，风不大，正好坐下来聊聊天。你慢慢说，我一直在听。

3. Click "Start recording" → 3-second countdown → 12 s recording with a progress bar
4. Whisper transcribes it and compares against the script:
   - ≥ 60 % match → saved, **switched to immediately**, and she says a line to demonstrate
   - < 60 % → "not accurate enough, please re-record"

**Why the script matters**: cloning needs both the reference audio and the exact text spoken. Previously whisper transcribed it and a single wrong character made the clone drift. Using the script text removes that error, so reading from the screen beats improvising.

While recording: don't rush, don't misread, stay a fist's length from the mic, keep the room quiet.

### 8.3 Clone from an existing recording

Right-click → Voice & lip sync → Voice → **➕ Clone a voice from a recording…**: pick a wav/mp3 → name it → optionally type what it says → converted to 24 kHz mono into `voices\<name>\` and switched to.

### 8.4 Managing voices

- Rename: `✏ Rename a cloned voice`
- Delete: `🗑 Delete a cloned voice`
- Browse: `📂 Open the cloned-voice folder`
- Each voice is `voices\<name>\ref.wav` + `ref.txt` (one line of text) and can be copied to another machine

### 8.5 "My voice" (auto-accumulated samples)

What you say is quietly kept as samples (`voice_samples\s_*.wav` + matching `.txt`). Once there is enough, `master_ref.wav` is built as the reference, and `🗣 Use my voice (N s sample)` becomes available.

If the samples are messy, drop a clean clip in manually (`xxx.wav` + `xxx.txt`) and click "Rebuild my reference audio".

### 8.6 Cloning service

`clone_tts.py` is a local HTTP service on port **11435**:

```
POST http://127.0.0.1:11435/tts
{"text": "what to say", "ref": "reference.wav path", "ref_text": "the words in the reference"}
→ {"ok": true, "path": "output.wav"}
```

On first use with a cloned voice the service may not be running; she starts it automatically (weights take ~40 s to load), shows "clone voice did not synthesize (engine up yet?)", and falls back to an online voice for that line. You can also start it with `启动我的声音.bat`.

---

## 9. Environment & model check

Right-click → Environment & model check, which opens an 860×620 panel.

- Three buttons on top: **Check** (re-scan) / **Stop** (kill a running install) / **Install checked** (install ticked items one by one)
- The list has two sections:
  - **Environment · runtime**: torch (CUDA build), audio I/O, F5-TTS runtime, Faster-Whisper, transformers, PySide6, ffmpeg
  - **Models · weights**: F5-TTS clone weights, whisper recognition weights, Qwen2.5-1.5B, DeepSeek-R1-1.5B, Qwen2.5-3B, DeepSeek-R1-7B
- Four columns per row: checkbox / item / status (green "installed", red "missing, X GB") / note
- A log pane at the bottom streams install progress

Tick what is missing and click Install checked; downloads run serially through the hf-mirror China mirror and can be stopped.

---

## 10. Configuration `config_girl.json`

All state lives in this one file. Delete it and it is rebuilt (position and voice have to be set again).

| Key | Example | Meaning |
|---|---|---|
| `x` / `y` | 1332 / 714 | Window top-left coordinates |
| `scale` | 0.62 | Size (1.0 = 100 %) |
| `lang` | `zh` | UI language: `zh` / `hant` / `en` / `ja` / `ko` |
| `voice` | `clone:我的声音` | Voice: an online name / `master` (my voice) / `clone:<name>` |
| `rate` | `+8%` | Speech rate |
| `ai_name` | MOCO | Her name (used in speech and signature) |
| `ai_mode` | `cloud` | `local` / `cloud` |
| `ai_cloud_model` | `glm-4.7-flash` | Cloud model |
| `ai_cloud_provider` | `zhipu` | Provider |
| `ai_cloud_key` | your key | Fill in your own; never share it |
| `local_model` | `ds` | `qwen` / `ds` / `3b` / `7b` |
| `ai_url` | `http://127.0.0.1:11434` | Local brain address |
| `ai_speak` | true | Read answers aloud |
| `ai_mic_seconds` | 3.0 | Recording length |
| `hold_to_talk` | true | Hold to talk |
| `preload_local` | false | Preload the local model at startup |
| `chat_watch_on` | true | Watch the chat window |
| `chat_auto` | true | Auto-reply without confirmation |
| `chat_sign` | true | Append the signature |
| `chat_interval` | 2.5 | Chat scan interval (s) |
| `danmu_on` | false | Danmaku assistant |
| `city` | 广州市 | City for weather |
| `thermo_on` | true | Show the thermometer |
| `thermo_dock` | `right_top` | Which corner it follows |
| `thermo_zoom` | 0.22 | Thermometer size |
| `thermo_clear` | true | Transparent background |
| `pet_locked` / `thermo_locked` | false | Lock position |
| `autostart` | true | Start with Windows |
| `sensitivity` | 0.7 | Lip sensitivity |
| `binds` | Numpad . / 1 / 2 / 3 | Action hotkeys (recording is Numpad .) |

If you break it, delete the file and restart to get defaults.

---

## 11. Command line

```
.venv\Scripts\pythonw.exe pet.py [options]
```

| Option | Meaning |
|---|---|
| `--slot girl` | Which character (only `girl` for now; uses `assets_girl` + `config_girl.json`) |
| `--pos right` / `--pos left` | Which screen edge she appears from on first run |
| `--allow-dup` | Allow a second instance (debugging only) |
| `--preview <name>` | Render one preview image and exit |

---

## 12. Scripts

| Script | What it does | When |
|---|---|---|
| `install.bat` | Create `.venv`, install core deps, offer the local model and voice cloning | First run or a new machine |
| `run.bat` | Start her | Daily |
| `安装我的声音.bat` | Install F5-TTS + torch cu128 + weights (~3 GB) | When you want your own voice |
| `启动我的声音.bat` | Start the cloning service alone (skips if already running) | Manual start when cloning is silent |
| `停止我的声音.bat` | Stop the cloning service | To free VRAM |
| `下载AI模型.bat` | Download a local chat model (Qwen2.5-1.5B by default, ~3 GB) | For offline chat |
| `启动AI大脑.bat` | Start the local brain service alone | Usually automatic |
| `停止AI大脑.bat` | Stop the local brain | To save memory |

---

## 13. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Double-clicking the launcher does nothing | A previous instance is still running (singleton lock) | Check the tray; right-click → Exit first |
| She ignores me | Mic taken by another app / hotkey not bound | Right-click and watch the Status volume line — it must move while you speak |
| Long silence, only "I'm thinking" | Slow network or waiting on the cloud | Wait a few seconds; try a local model |
| She stops answering after several questions | The 8-per-60 s throttle | Wait a minute; it resets automatically |
| Cloned voice is silent, fell back to an online voice | Cloning service not running / weights incomplete | Run `启动我的声音.bat` and check `%TEMP%\clone_srv.log` |
| Voice sounds like someone else | Noisy reference or misread script | Re-record with "Record a sample now", read the script, quiet room |
| Cloud gives no answer | Expired key / no quota | AI chat → Cloud model, re-select and re-enter the key |
| Thermometer shows no temperature | No network / city lookup failed | Right-click the thermometer to refresh; check `city` |
| Pet or thermometer won't move | "Lock position" is ticked | Untick it |
| Lip sync is off | New artwork without recalibration | Lip sensitivity → Box the mouth |
| Character shows as a black box | Image is not a transparent PNG | Use an alpha PNG with the subject centred |
| Dialog covers her | Old dialogs did not dodge | All dialogs now reposition next to her; report any that still cover |

---

## 14. Models and dependencies: where they come from

Everything goes through China mirrors — no VPN needed. Python packages use the Huawei Cloud mirror; weights use hf-mirror.

### 14.1 Python dependencies (the installer handles these)

| Name | Version | Purpose | Command |
|---|---|---|---|
| PySide6 | ≥6.6 | UI | `pip install PySide6` |
| numpy | <3 | Numerics | `pip install "numpy<3"` |
| rapidocr-onnxruntime | ≥1.3 | On-screen OCR (danmaku / chat) | `pip install rapidocr-onnxruntime` |
| edge-tts | ≥6.1 | Online voices | `pip install edge-tts` |
| sounddevice / SoundCard | ≥0.4 | Mic capture | `pip install sounddevice SoundCard` |
| pillow / opencv-python | ≥10 | Image handling | `pip install pillow opencv-python` |
| faster-whisper | latest | Speech recognition | `pip install faster-whisper` |
| f5-tts | 1.2.0 | Voice cloning engine | `pip install f5-tts` |
| torch / torchaudio | **2.11.0+cu128** | GPU compute | `pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128` |
| transformers | ≥4.40 | Local model loading | `pip install transformers` |
| accelerate / safetensors / huggingface_hub | — | Local model loading | `pip install accelerate safetensors huggingface_hub` |

Mirror suffix: `-i https://mirrors.huaweicloud.com/repository/pypi/simple`

> ⚠ **Known trap**: `pip install f5-tts` silently downgrades torch to the CPU build. After installing, reopen Environment check and confirm the torch row is still green; if it turned red, rerun the cu128 command above.

### 14.2 Model weights (download as needed)

| Model | Purpose | Size | URL | Location |
|---|---|---|---|---|
| **Systran/faster-whisper-small** | Speech recognition | 464 MB | `https://hf-mirror.com/Systran/faster-whisper-small` | `models\whisper\` (auto) |
| **SWivid/F5-TTS** (F5TTS_v1_Base) | Voice cloning | 1.3 GB | `https://hf-mirror.com/SWivid/F5-TTS` | HF cache `~\.cache\huggingface\hub\models--SWivid--F5-TTS` (auto) |
| **Qwen/Qwen2.5-1.5B-Instruct** | Local brain (default) | ~3 GB | `https://hf-mirror.com/Qwen/Qwen2.5-1.5B-Instruct` | `models\Qwen2.5-1.5B-Instruct\` |
| **deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B** | Local brain (thinks first) | ~3 GB | `https://hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B` | `models\DeepSeek-R1-Distill-Qwen-1.5B\` |
| **Qwen/Qwen2.5-3B-Instruct** | Local brain (smarter) | ~7 GB | `https://hf-mirror.com/Qwen/Qwen2.5-3B-Instruct` | `models\Qwen2.5-3B-Instruct\` |
| **deepseek-ai/DeepSeek-R1-Distill-Qwen-7B** | Local brain (strongest; needs CPU offload on 8 GB) | ~15 GB | `https://hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-7B` | `models\DeepSeek-R1-Distill-Qwen-7B\` |

**One-command download** (recommended; uses the mirror and resumes):

```
.venv\Scripts\python.exe download_model.py qwen    # Qwen2.5-1.5B
.venv\Scripts\python.exe download_model.py 1.5b    # DeepSeek-R1 1.5B
.venv\Scripts\python.exe download_model.py 3b      # Qwen2.5-3B
.venv\Scripts\python.exe download_model.py 7b      # DeepSeek-R1 7B
```

Or double-click `下载AI模型.bat`, or tick the items in Environment check and click Install checked.

**Manual download**: open the hf-mirror link above → Files tab → download `config.json`, `tokenizer*`, `*.safetensors`, and place them under `models\<repo-name>\` in the same structure. Skip `pytorch_model*.bin` (legacy format, unused).

### 14.3 Cloud models (no download, needs a key)

| Provider | Models | Signup / key URL | Notes |
|---|---|---|---|
| Zhipu AI | `glm-4-flash-250414`, `glm-4.7-flash`, `glm-4-flash` | open.bigmodel.cn/usercenter/apikeys | Free tier; 4.7-flash is smarter but rate-limits sooner |
| Volcengine Ark (Doubao) | `doubao-seed-1-6-flash-250828`, `doubao-lite-4k` | console.volcengine.com/ark | Free tier; enable the model first |
| SiliconFlow | `Qwen/Qwen2.5-7B-Instruct` | cloud.siliconflow.cn/account/ak | Credit on signup |
| Alibaba Bailian | `qwen-flash` | bailian.console.aliyun.com | Free tier |
| Tencent Hunyuan | `hunyuan-lite` | console.cloud.tencent.com/hunyuan/api-key | Free |
| OpenRouter | models ending in `:free` | openrouter.ai/keys | Needs international access |

**How to configure**: right-click → AI chat → Which brain → **Cloud model…**. In the dialog, pick a provider on the left; the right side shows the model name, endpoint, and a blue "🌐 sign up / get an API key" link that opens the signup page in your browser. Paste the key and click Save and use.

With no key configured, selecting a cloud model or simply typing in the chat window also opens this dialog automatically.

The key is stored as `ai_cloud_key` in `config_girl.json` — **never share that file**. To switch back: AI chat → Which brain → Local model.

### 14.4 System software

| Name | Purpose | Where | Notes |
|---|---|---|---|
| **FFmpeg** | Audio transcoding (clone from file, play mp3) | `https://www.gyan.dev/ffmpeg/builds/` or `winget install Gyan.FFmpeg` | Must answer `ffmpeg -version` and be on PATH |
| **NVIDIA driver** | GPU compute | `https://www.nvidia.cn/drivers/` | `nvidia-smi` must list the GPU |
| **VC++ runtime** | Some DLLs | Microsoft | Usually preinstalled |

### 14.5 VRAM usage (measured on an RTX 4060 Laptop, 8 GB)

| Combination | VRAM | Notes |
|---|---|---|
| Pet + edge voices | < 0.5 GB | Leanest; online synthesis only |
| + whisper small | ~1.2 GB | Speech recognition |
| + F5-TTS cloning | ~2.5 GB | Your own voice |
| + local brain 1.5B | ~4.5 GB | Fully offline |
| + local brain 7B | Overflows | Needs CPU offload, very slow; not recommended on 8 GB |

---

## 15. What the v1.0 cleanup removed

**Removed** (1.39 GB saved):

- `venv-tts/` (1.42 GB) — the old second TTS environment, merged into `.venv`
- `models/F5-TTS/` (empty), an old leftovers folder, `__pycache__/`
- `config.json` (legacy config; `--slot girl` only ever reads `config_girl.json`)
- `voice/*.mp3` (playback cache) and `voice_out/*.wav` (clone previews) — both regenerate

**Changed**:

- All install/launch scripts now use `.venv`, never `venv-tts` or ComfyUI's Python
- `启动我的声音.bat` checks the port and won't start a duplicate
- The pet has a **singleton lock**
- `download_model.py` supports `qwen / 1.5b / 3b / 7b`
- The four local models can be ticked and downloaded from Environment check
- `local_model` moved from an invalid `7b` to `ds` (the only fully downloaded model); `ai_mode` back to `cloud` + `glm-4.7-flash`

---

## 16. Installer (v1.1.1 full build)

Download [MOCOAI_v1.1.1.exe](https://github.com/jiajingop/moco/releases/download/1.1.1/MOCOAI_v1.1.1.exe) (111 MB). Older builds are on the repository's **Releases** page.

### 16.1 What is and is not included

| Included | Not included (deliberately) |
|---|---|
| The pet itself (compiled exe, no Python needed) | Heavy dependencies (torch / transformers / faster-whisper / F5-TTS) |
| Artwork, icon, thermometer, dialogs | Local model weights (several GB — copy them in or download from the panel) |
| `runtime\python-embed.zip` + `get-pip.py` (portable Python 3.10, ~8 MB) | Any cloud key, your cloned voices, chat history |
| Four scripts: `ai_brain.py` / `asr_once.py` / `clone_tts.py` / `download_model.py` | ollama |

Key point: **dependencies are not bundled into the exe; they are downloaded during setup.** The installer only ships a small Python that can run pip; everything else is installed from the panel.

### 16.2 First thing after installing: install dependencies

Right-click → **Environment & model check** → the missing runtime items are pre-ticked → click **Install checked**.

The first install does three things:

1. Extracts `runtime\python-embed.zip` into `engine\` (producing `engine\python.exe`)
2. Bootstraps pip into that portable Python with `get-pip.py`
3. Runs `pip install` for the ticked items into `engine\Lib\site-packages`

torch comes from the CUDA index (`download.pytorch.org/whl/cu128`) and takes 2–3 GB; slowness is normal, and the log scrolls progress. Stop is available at any time.

Afterwards the exe uses `engine\python.exe` for the brain and speech recognition — no source tree, no `.venv` required.

### 16.2.1 If the panel fails, use the .bat fallbacks

Three double-clickable fallbacks ship in the install directory; their output appears in a console window so you can see exactly where it stops:

| File | What it does |
|---|---|
| `install_deps.bat` | Extract portable Python → install pip → torch (CUDA) → audio/ASR/model loading → F5-TTS → self-check printing every version |
| `修复torch-CUDA.bat` | Reinstalls the CUDA torch build when the self-check reports "CUDA available: False" |
| `安装模型.bat` | Menu-driven: 1=Qwen1.5B, 2=DeepSeek1.5B, 3=Qwen3B, 4=DeepSeek7B, 5=whisper, 6=F5-TTS weights, 9=list what is already downloaded |

Usage: **double-click `install_deps.bat` and let it finish**. If interrupted, run it again — completed downloads are not repeated.

Notes:

- It verifies `runtime\python-embed.zip` first and downloads the 8 MB archive from python.org if missing
- `engine\` can be deleted and rebuilt at any time; models under `models\` are unaffected
- The old "F5-TTS weights" step used to start the service and fetch weights in one go, which looked like a hang; it now only downloads `F5TTS_v1_Base` (~1.3 GB)
- ffmpeg is only needed for transcoding; speech and cloning work without it

### 16.3 Getting local models

- **Models are not pre-ticked** (to avoid multi-GB downloads by accident). Tick what you want under Models · weights, then Install checked.
- You can also copy a whole `Qwen2.5-1.5B-Instruct` / `DeepSeek-R1-Distill-Qwen-*` directory into `models\`
- To save space: tick unwanted models and click the red Delete models (asks for confirmation and shows the total GB)
- ollama works too: with ollama installed, "Start the local model" runs `ollama serve` first and then loads the model

### 16.4 One instance per computer

The lock file lives at `%LOCALAPPDATA%\DesktopPet\pet.lock`, **independent of the install directory**: a source build and an installed build still block each other, showing "MOCO: one is already running". The lock clears 15 s after a forced kill.

A virtual machine counts as a different computer, so host and VM can each run one.

### 16.5 Uninstall

Start menu → MOCO → Uninstall, or Settings → Apps → MOCO. Uninstalling deletes the install directory, including `voices\` and chat history — copy out any voices you want to keep.

### 16.6 Moving to another machine

Copying the installer exe across and installing is the simplest route. For a portable move, copy the entire `dist_exe\MOCOAI\` directory and run the exe inside; add a shortcut to `shell:startup` yourself if you want autostart.

---

## 17. Dependency and model sources (manual install)

The panel's Install checked handles this automatically; the tables below exist so you know where it pulls from and where to fetch manually. Everything goes through `hf-mirror.com`.

### 17.1 Runtime

| Item | Installed to | Source |
|---|---|---|
| Python 3.10 portable | `engine\` | Bundled as `runtime\python-embed.zip`; otherwise python.org/downloads/windows |
| pip | `engine\Lib\site-packages` | Bundled as `runtime\get-pip.py`; otherwise bootstrap.pypa.io/get-pip.py |
| torch (CUDA 12.8) | `engine\` | pytorch.org/get-started/locally → `download.pytorch.org/whl/cu128` |
| torchaudio / soundfile | `engine\` | PyPI (`pip install torchaudio soundfile`) |
| F5-TTS | `engine\` | PyPI `f5-tts`; source github.com/SWivid/F5-TTS |
| faster-whisper | `engine\` | PyPI `faster-whisper` (bundles ctranslate2; no extra CUDA libs) |
| transformers | `engine\` | PyPI `transformers` |
| ffmpeg | System PATH | gyan.dev/ffmpeg/builds essentials, or `winget install Gyan.FFmpeg` |

### 17.2 Model weights

| Model | Location | Source | Size |
|---|---|---|---|
| Qwen2.5-1.5B-Instruct | `models\Qwen2.5-1.5B-Instruct` | hf-mirror.com/Qwen/Qwen2.5-1.5B-Instruct | ≈3 GB |
| Qwen2.5-3B-Instruct | `models\Qwen2.5-3B-Instruct` | hf-mirror.com/Qwen/Qwen2.5-3B-Instruct | ≈6 GB |
| DeepSeek-R1-Distill-Qwen-1.5B | `models\DeepSeek-R1-Distill-Qwen-1.5B` | hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B | ≈3.4 GB |
| DeepSeek-R1-Distill-Qwen-7B | `models\DeepSeek-R1-Distill-Qwen-7B` | hf-mirror.com/deepseek-ai/DeepSeek-R1-Distill-Qwen-7B | ≈15 GB |
| F5-TTS weights | `models\HF_HUB\models--SWivid--F5-TTS` | hf-mirror.com/SWivid/F5-TTS | ≈1.3 GB |
| faster-whisper small | `models\whisper` | hf-mirror.com/Systran/faster-whisper-small | ≈0.5 GB |
| ollama | System | ollama.com/download | ≈1 GB |

### 17.3 Generic manual download

With `engine\` in place, use its pip to pull from the Hub through the mirror:

```bat
set HF_ENDPOINT=https://hf-mirror.com
engine\python.exe -m pip install huggingface_hub
engine\python.exe -m huggingface_hub.commands.huggingface_cli download Qwen/Qwen2.5-1.5B-Instruct --local-dir models\Qwen2.5-1.5B-Instruct
```

You can also browse `hf-mirror.com/<repo>/tree/main` and download every `*.json` and `*.safetensors`, mirroring the same directory structure under `models\` — the result is equivalent.

---

MIT licensed. Third-party components: F5-TTS (MIT), faster-whisper (MIT), edge-tts (GPL-3.0), PySide6 (LGPL-3.0), ollama (MIT).
