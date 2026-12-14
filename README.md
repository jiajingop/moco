# moco
mocoai
# MOCO Desktop Pet v1.0 — Release Notes

# MOCO Desktop Pet v1.0 — Release Notes

Released 2026-12-14. Externally and internally this is **1.0** (`APP_VERSION = "1.0"` in `pet.py`; the exe reports `1.0.0.0`).

The earlier 1.2 / 1.3 builds were internal trials; everything in them is folded into this release and they are no longer shipped.

---

## Highlights

### Right-click menu rebuilt

The first level was flattened from thirty-odd items down to **11**:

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

Second levels are grouped rather than one long column:

- **Voice & lip sync** → voice (which is in use) / key-click sound / lip-sync sensitivity, plus five toggles (hands follow typing, raised-hand amount, tap once to preview, floating letters follow the real keyboard, letters rise from keycaps)
- **AI chat** → three common actions + which brain / listen to me / which local model / connection settings
- **Environment & models** → panel entry, preload toggle, start / restart / stop the local model

### Character picker folded into Appearance

- First row is fixed grey text `● My artwork (current character)` — a label, not a button
- The two "use my own artwork…" / "use an open-mouth artwork…" file pickers are gone
- Change the character by **dragging an image onto the pet**, or via "Another character (N)"
- "Back to my artwork", "Fix lips: align the mouth", "Open character folder…" remain

### Two actions retired

`Typing` and `Angry typing` are gone from all three places at once: not in the menu, not in the rebind dialog, hotkeys no longer respond (numpad 1 / 2 do nothing).

Not to be confused with the **hands follow typing** toggle under Voice & lip sync — that one animates the hands as you type and is unaffected.

### Danmaku assistant folded in and disabled

`Danmaku assistant (not tested yet, disabled)` now sits as a submenu under Chat assistants (WeChat/QQ), the whole group greyed out. Its toggles, screen region, and scan interval are preserved for when it is tested.

"Speech bubble while answering" was promoted to the Chat assistants level and works normally.

### Startup hang — root cause fixed

The culprit was not the clone engine. It was the tray menu running `ollama list` while the window was being constructed:

```
window ctor → build_tray() → menu() → ollama_list() → subprocess.run(["ollama","list"], timeout=3)
```

While ollama is busy loading a model it does not answer; on Windows the timeout expires but the call still blocks on the pipe, so the main thread waits forever. Symptom: stuck on the splash screen with ollama spawned in Task Manager.

Three fixes:

1. Tray menu is now built on demand at right-click (`on_tray`); construction never touches it
2. `ollama_list()` runs on a worker thread, the main thread waits at most 3 s, plus a 60 s result cache
3. `rebuild_tray()` no longer calls `setContextMenu(menu())` again

Measured: window constructed in 0.70 s, shown at 0.7 s total.

Also fixed `%TEMP%\pet_hang.log` being undeletable — the `faulthandler` handle was never closed, and Windows refuses to delete an open file. On successful startup the handle is now closed and the small file removed.

### Clone engine detection fixed in the source build

`_find_weights()` was rewritten. In the HuggingFace cache the weights live at `snapshots/<hash>/F5TTS_v1_Base/*.safetensors` — three to four levels deep. An earlier speed optimisation narrowed the scan to two levels, so an installed engine was reported as `none` and every launch offered to "install the clone engine" — which users experienced as "can't download, can't repair, can't use".

Directories named `models` / `ckpts` / `checkpoints` / `F5TTS_v1_Base`, and everything under `snapshots/*`, may now be walked recursively; other directories are still probed only two or three levels deep, so there is no full-tree scan.

Measured: `engine_state = ready` in 0.002 s; `/health` returns `{"ok": true, "ref": true}`; POST synthesis returns HTTP 200 in 2.1 s for a 132 KB wav; speech through a cloned voice works.

### No preload of the local model by default

`preload_local` defaults to `false`: startup does not touch ollama and loads nothing. A settings toggle enables preloading at boot; asking a question still warms the model on demand regardless of the toggle.

### No cloud key means local, always

The "dropdown says cloud but typing raises an error" case is gone. Cloud is selected only when a key is present.

---

## Installing

**Prebuilt:** download `release/MOCOAI_安装程序_v1.0.exe` (95 MB), run it, click Next. It does not auto-start afterwards — launch MOCO from the desktop icon. First frame in about one second.

**From source:** see the Quick Start section of the [README](README.md).

Either way, model weights are not bundled. Use right-click → Environment & models → Environment & model check to download only what you need.

---

## Known limitations

- Windows 10/11 x64 only; Python 3.10 / 3.11 (torch and f5-tts wheels are incomplete on 3.12+)
- `ime_letters` — mirroring the characters you actually type — is off by default. Reading input fields across processes crashes natively in some applications; this is a deliberate trade-off
- The danmaku assistant is untested and greyed out
- No artwork, weights, or offline voice pack are bundled; first launch shows the built-in placeholder character
- Running the local LLM and voice cloning at the same time is tight on 8 GB VRAM (1–3 GB each)

---

## Docs

- [README](README.md) — project overview, features, setup
- [使用说明.md](使用说明.md) — full Chinese manual, menu by menu
- [CHANGELOG.md](CHANGELOG.md) — version history

After changing code, sync the version in three places: `installer/version_info.txt`, `installer/佳佳桌宠.iss`, and `pet.py:APP_VERSION`.
by. Naleng.com & Naleng.cn

