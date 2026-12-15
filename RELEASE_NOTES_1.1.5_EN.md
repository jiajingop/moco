# MOCO v1.1.5 Release Notes (language work + bug fixes)

> **Where to publish**: create tag `1.1.5` (tag name = version), attach `MOCOAI_v1.1.5.exe` and `MOCOAI_v1.1.5_test.exe`.
> The old `1.1.3` release folder stays as it is — old direct links still point there.
>
> Other languages: `RELEASE_NOTES_1.1.5.md` (简体中文) · `RELEASE_NOTES_1.1.5_繁體.md` · `RELEASE_NOTES_1.1.5_JA.md` · `RELEASE_NOTES_1.1.5_KO.md`

## In one line

This release closes out the language pack **and** fixes long-standing bugs: the English / Japanese / Korean UI now covers everything that was still hard-coded Chinese, Traditional Chinese follows automatically; **speech speaks five languages for the first time** (Chinese / Traditional Chinese / English / Japanese / Korean each have their own voices and switch per sentence); and the bugs users kept reporting — "the environment panel stays Chinese", "clicking the chat assistant does nothing / the switch does not stay on", "menus open off-screen" — are fixed at the root.

## 1. Five languages: translation and adaptation

The UI languages are Simplified Chinese, Traditional Chinese, English, Japanese and Korean. This version fills the English / Japanese / Korean gaps; Traditional Chinese follows from the Simplified text through whole-sentence conversion.

| Area | What was done |
|---|---|
| Menus (levels 1–3) | Every menu is re-translated **when it opens**, not just the first level; separately popped submenus such as "Voice & lips" and "AI" are covered too |
| Rows with built-in widgets | Split rows like "Chat assistant" and "Local \| OLLAMA" translate both halves and recompute width from the translation |
| On/Off labels | On / Off, オン / オフ, 켜짐 / 꺼짐, 開 / 關 — including the transient "starting… / stopping…" and "confirm?" |
| Tooltips | 26 tooltips completed (thermometer, autostart, online switch, language, AI clipboard master switch, chat assistant split row…) |
| Chat window | Title "Chat with MOCO", input placeholder, send button, bottom bar Local / Cloud / Online |
| Environment & models panel | Window title, 7 buttons, 4 table headers, both group names, every item name and note, status column (ready / installed / partial / missing / available / source unreachable), all dialogs, the green log at the bottom |
| Skins and back-wall themes | All theme names (frost, neon, code wall, snowflake, plum, sakura, ginkgo, embers, lantern, firefly, meteor, drizzle, jade, carbon, dusk, aurora, blossom, amber, ink, deep sea, frosted glass, follow system) |
| Lip-sync calibration / dressing / recorder / updater / voice / AI clipboard | 57 leftover Chinese literals in these groups now go through `TR()` |
| Immediate effect | Panels and windows that stay open switch language on the spot, no restart |

**Adaptation problems fixed as well**:

1. **The panel was always Chinese**: `env_check._T()` did `import pet`, but at runtime the main module is `__main__`, so it re-ran the whole app and used a second copy stuck on the default language — fine offscreen, always Chinese on a real install. Startup now registers `__main__` as `pet`, and `_T()` prefers the module that is actually running.
2. **Translations broke widget widths**: split rows recompute their minimum width and elide both halves, so long Japanese/Korean words no longer push "Settings ›" out of the box.
3. **Submenu titles were never translated**: names such as "Which app to watch" were baked in at build time and stayed Chinese in EN/JA/KO; they now pass through `TR()` when built.
4. **The version row was Chinese too**: "Version v1.1.5" now shows as Version / バージョン / 버전.
5. **Traditional Chinese uses Taiwan wording**: the converter is now `s2twp` — 設定, 軟體, 視窗, 著, 記憶體, 預設 instead of mainland wording in traditional characters.
6. **Japanese gaps closed**: the `AI 會話` key had been written in Japanese, so the menu showed the Chinese "AI 对话"; fixed, plus missing entries such as「バージョン」. Measured: zero Chinese leftovers in the English and Korean menus.

## 2. Speech in five languages

Until now the voice was Chinese-only — with an English or Japanese UI the words were foreign but the timbre was still Chinese. This release adds:

**Official voices per language** (right-click → Voice & lips → Voice):

| Language | Voices |
|---|---|
| Simplified Chinese | Xiaoxiao (F, gentle), Yunxi (M, natural), Xiaoyi (F, youthful), Yunjian (M, steady), Liaoning Xiaobei (F, northeastern) |
| Traditional Chinese | HsiaoChen (F, Taiwan), YunJhe (M, Taiwan), HsiaoYu (F, Taiwan) |
| English | Aria (F, US), Guy (M, US), Jenny (F, US), Ryan (M, UK) |
| Japanese | Nanami (F), Keita (M) |
| Korean | SunHi (F), InJoon (M) |

**"Voice follows the language" is on by default**:

- Chinese text uses a Chinese voice, English an English one, Japanese a Japanese one — **the language of the sentence itself decides**, not the UI language. So an English sentence inside a Chinese UI (or the reverse) still sounds right.
- With the Traditional Chinese UI, Han text automatically uses the Taiwan voice (HsiaoChen).
- Turn the switch off to lock the voice you pick; each language remembers its own last choice.
- Cloned voices (`clone:xxx`, "my voice") are unaffected: a clone stays a clone and is never overridden by the automatic switch.

**Offline**: only when online synthesis fails does it fall back — first the local voice pack (a sentence said before plays the original audio), then the local reference samples made by "save official voices locally" (the cloning engine re-synthesises in the same timbre), and finally the Windows system voice, picking a voice that matches the language when one is installed.

## 3. Bugs fixed

| Problem | Symptom | Fix |
|---|---|---|
| Panel ignores the language | Switching to English / Traditional leaves the panel title, headers, status column and log in Simplified Chinese | Register `__main__` as `pet` and let `_live_pet()` prefer the running module; verified in en / hant / zh |
| Chat assistant "clicking does nothing" | Clicking "Settings ›" shows no window although the log says it opened | ① clamp the menu into the screen work area (`fit_on_screen`); ② force the settings menu on top (the pet itself is always-on-top and used to cover it); ③ shift it left when it would overlap the pet |
| Chat assistant "release does nothing" | Press highlights, release does nothing | Fire on **press**, plus a menu-level fallback (`actionAt` → `handle_click`) — both paths open it |
| Chat assistant "switch does not stay on" | The switch lights up then flips back off | It used to force itself off when no WeChat/QQ window was found; now it **waits for the window**: polls every 3 s, attaches automatically and says so via toast |
| Chat assistant reads the wrong area | After switching apps the capture includes the conversation list | Per-app crop ratios: WeChat/QQ 22% left column, Telegram / WhatsApp 30% left and a taller input box |
| Crash on exit (fixed earlier in 1.1.5) | `AttributeError: meter` when quitting with lip-sync off | Null guard before exit |
| Half-finished danmaku helper | A group of greyed "not tested yet" entries in the menu | **Removed entirely** — menu, config, background thread and strings; `pet.py` about 380 lines shorter |

## 4. Chat assistant: two more apps

The menu row is now called "Chat assistant" — no more "(WeChat/QQ)", since it can watch six apps.

"Which app to watch" went from 5 to 6 entries:

| App | Process | Crop (left / top / bottom) |
|---|---|---|
| WeChat / QQ / DingTalk | unchanged | 22% / 9% / 72% |
| Feishu / Lark | unchanged | 24% / 9% / 74% |
| Telegram | `telegram.exe` | 30% / 7% / 78% |
| **WhatsApp (new)** | `whatsapp.exe`, `whatsapp beta.exe`, `whatsappbusiness.exe` | 30% / 7% / 76% |

The flow is unchanged: find window → capture the chat area → OCR → draft with AI → paste → Enter. Sending is still `Ctrl+V` + `Enter`; both apps send on Enter by default, so no settings to change.

## 5. Old configs keep working

- Settings, chat history, artwork, voice and back wall stay in the same folder; installing over an older version loses nothing.
- Leftover `danmu_*` keys from the removed danmaku helper are dropped on load and never carried into the new version.

## 6. Downloads

| File | Size | Notes |
|---|---|---|
| `MOCOAI_v1.1.5.exe` | ~95 MB | Installer, click Next through it |
| `MOCOAI_v1.1.5_test.exe` | same package, renamed | Same version, for testing the update path; after install the version is still 1.1.5 |
| `MOCOAI_v1.1.5_目录版.zip` | ~122 MB | Portable folder, unzip and run `启动MOCO.bat` |
| `MOCOAI_v1.1.5_portable.exe` | ~109 MB | Single file, runs from a USB stick |
| `MOCO-Desktop-Pet_v1.1.5_源码.zip` | ~44 MB | Source, includes the five-language manuals |

> Version markers: `APP_VERSION=1.1.5` in the program, installer `MyVer=1.1.5`, `VersionInfoVersion=1.1.5.0`, and the version row at the bottom of the menu — all four agree.
