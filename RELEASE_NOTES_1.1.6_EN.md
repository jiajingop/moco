# MOCO v1.1.6 Release Notes (Wood desktop · Mousepad · Full menu & window localization · Slimming)

> **Where it ships**: a new tag `1.1.6` (tag name = version). Attachments: `MOCOAI_v1.1.6.exe` and `MOCOAI_v1.1.6_test.exe`.
> The older `1.1.5` / `1.1.3` folders stay untouched — old direct links still point there.
>
> Other languages: `RELEASE_NOTES_1.1.6.md` · `RELEASE_NOTES_1.1.6_繁體.md` · `RELEASE_NOTES_1.1.6_JA.md` · `RELEASE_NOTES_1.1.6_KO.md`

## In one line

This build **builds her an actual desk**: a solid-wood desktop sits under her hands — swappable material, custom image, adjustable opacity — with a mousepad on top; the on-screen mouse rests on the pad, glides with your real cursor and ripples when clicked. **Keyboard editing moved into the menu**, so you no longer hunt for a tool in the folder. English / 日本語 / 한국어 now cover the last untranslated strings in menus and standalone windows, 繁體中文 follows automatically, the first-level 「Mirror (facing you)」 entry is gone, and release builds no longer carry admin mode.

## 1. Desk: wood desktop + mousepad

Her hands used to float above nothing. Now there is a desk.

**Wood desktop** (right-click → Keyboard & Mouse → Wood desktop):

| Item | What it does |
|---|---|
| Wood desktop: on / off | The plane under her hands becomes a solid-wood top — bottom layer, beneath her and the keyboard |
| Material / pattern | Built-in woodgrain, or pick your own image (png / jpg) as the desktop pattern |
| Pattern rotation | −180° to 180°, clockwise; 0 = upright |
| Opacity | 100 = original, below 100 shrinks, above 100 enlarges |
| Grain direction | Flip the woodgrain horizontally / vertically |
| Desktop size (stretch) | Long side as a percentage of screen width, 5–80 |
| Desktop position (2 steps) | Same step-by-step guide as the keyboard: horizontal first, then vertical, live preview while dragging |
| Custom color / upload image | A desktop is generated on the spot and applied |
| Restore default layout | One click back to the built-in placement |

**Mousepad** (right-click → Keyboard & Mouse → Mousepad):

- On / off: a pad lies on the woodgrain and the mouse rests on it (the pad **does not follow the cursor** — only the mouse moves).
- Size / direction / height / color: sliders update live; a solid-color pad can be generated from a color picker.
- Custom pattern: png / jpg, saved as `键盘鼠标动作\mousepad_custom.png` and applied instantly.

**The mouse itself** (right-click → Keyboard & Mouse → Mouse): the on-screen mouse now **glides with your real cursor and tilts slightly**; pressing left / right / middle over her makes it ripple and lifts the matching hand (left = left hand, right = right hand, middle = both). Inactive while locked; click-through is unaffected. Its placement shares the keyboard's slider editor and is stored in `mouse_place.json` inside the character folder.

## 2. Keyboard editing lives in the menu

You used to open `tools_key_glow_editor.py` to nudge the keyboard. Now it is right-click → **Keyboard & Mouse → Keyboard layout**:

- Position / size: center X/Y, rotation (0–360, positive = clockwise), size, horizontal stretch, vertical stretch, shear, nudge X, nudge Y — press “Generate” when done.
- Rotation, color, keycaps and floating letters stay adjustable; the position / size sliders are admin-only (release builds have no admin mode, so they stay locked there).
- 「Show character art」 and 「Keyboard behind the character」 keep their behaviour; their UI was folded away.

**New first-level switch 「Show HUD icons」**: bubble, lock, online / local, G-V-M bar and thermometer beside her — one switch to hide or restore them all. With them hidden the desktop keeps only her and the keyboard (right-click me → Show HUD icons to bring them back).

## 3. Four languages: menus and windows completed

Languages = Simplified Chinese, Traditional Chinese, English, Japanese, Korean.

- **All 100 missing menu strings translated**: Voice & lip-sync, Keyboard & Mouse, Wood desktop, Mousepad, the desktop position wizard, update prompts, the three mouth-calibration hints, the character-area tooltip, record-window self-check messages… filled in for English / Japanese / Korean one by one against the source.
- **Odd single words too**: 「Keyboard & Mouse」, 「Show HUD icons」, 「Volume…」, 「Not bound」, 「Read selected text」, 「Open chat window」, 「My voice」.
- **Standalone windows follow**: translate window, connect-a-cloud-model, chat window, mouth box picker, mouth calibration, pet size / menu opacity / speech rate sliders, record window, update downloader, background wall, key-binding window — measured residual Chinese: 0 controls.
- **Key-binding buttons**: 「Not bound」, 「Read selected text」, 「Open chat window」 used to be hard-coded Chinese on the buttons; they now go through `TR()`.
- Traditional Chinese needs no separate word list: it is converted sentence-by-sentence at switch time using Taiwan wording (設定 / 軟體 / 視窗 / 記憶體 / 預設).

## 4. Menu slimming: 「Mirror (facing you)」 removed

- The first-level 「Mirror (facing you)」 row no longer appears; the first-level menu goes from 20 items to 19.
- The mirror capability itself is untouched: its sub-items and config remain, and any drag-reordered menu order is preserved.

## 5. Release builds drop admin mode

- New switch `ADMIN_MODE = False`: 「🛡 Admin mode…」 and 「🔒 Exit admin mode」 never appear; `_enter_admin_mode` and `open_menu_trim` are blocked; the auto-launched menu editor at startup is disabled.
- The 「Keyboard & Mouse › Mouse」 group folds away with it (it was admin-only anyway); only the keyboard remains. For mouse placement, use 「Mousepad」 and 「Mouse click effect」.
- The admin code stays in the source — set `ADMIN_MODE` back to `True` to restore it. Shipped 1.1.6 packages are unaffected.

## 6. Bugs fixed

| Problem | Symptom | Fix |
|---|---|---|
| Crash on exit | With lip-sync off, `meter` was empty → `AttributeError` | Null guard before exit; no error dialog anymore |
| Sub-menus not translated | Switching to EN / JA / KO left popped-out sub-menus in Chinese | Every menu is re-translated on popup; widget-based rows (switches, split bars) translate too |
| Special rows left in Chinese | 「Chat assistant」 split row, 「Local｜OLLAMA」 halves, the language row | Both halves go through `TR()`, widths recomputed from the translation, long text elided |
| Sub-menu titles untranslated | Titles like 「Which app」 / 「Connect & settings」 were hard-coded | Titles pass `TR()` at build time; `mkey` keeps the original for order memory |
| Hard-coded key-binding text | The binding window showed 「未绑定」 | Button seed text and action labels now pass `TR()` |
| New desk / mousepad rows untranslated | New rows were missing from the dictionary | 100 new entries added in one pass |

## 7. Compatibility

- Config, chat history, characters, voices and background walls stay in the same folder — a covering install loses nothing.
- The character stays `桌宠_03_少女` (4K art 3840×4608, 74-key glow aligned to the white keyboard in the art); missing new config keys fall back to defaults instead of raising.
- Old keys such as `admin_*` are still read and kept — they simply have no entry point in the UI now.

## 8. Pre-release patch batch (2026-12-19)

### 1. Dropping an image configures the main pet (standard mode)

- **Character library keeps only the main character**: the 14 old 1.1.5 characters with the wood table + keyboard baked into the art are withdrawn with their settings; `assets_lib` keeps `桌宠_03_少女`.
- **Three steps on drop**: cut out the sprite → render hi-res in the background → **apply the main pet's standard mode** (mouse position / size / rotation / layer, mouse sprites and pressed frames, keyboard corners, arm pose, keycap base / pressed frames / keymap), swapping `keys_glow\config.json` for the main pet's (3840×4608 canvas, centre 62 %/88 %, rotation 198°, size 0.38, 0.91 / 0.78, offsets −66.2/49) and regenerating **74 keycaps**.
- A failed hi-res step does not abort: standard mode is applied anyway and the message says so.

### 2. Settings panel

- **「Keyboard & Mouse › Keyboard editor」 is back** — no longer behind admin mode, so regular users can open it (「Open the slider editor…」, 「🔓 Release secondary keyboard binding」).
- **Only one desk / one mousepad can be picked**: both lists are exclusive groups (`QActionGroup`); custom images live in the same group.
- **Hover opacity defaults to 100 %**: old configs still on 0.30 are raised once to 1.00.

### 3. EXE-specific fixes

- **Empty desk on first run**: the asset copy out of `_internal` is now a **per-file top-up** instead of all-or-nothing; without a wood texture it falls back to `scene_table.png`, then draws one procedurally.
- **Drag-and-drop works inside the exe**: `run_tool_script()` imports the tool and calls `main()` in-process; `hiddenimports` gained the local tool modules plus `PIL`.
- **Environment window gained 「Pillow (PIL)」**, shown as built-in in the exe.

### 4. EXE assets and the desk panel

| Problem | Cause | Now |
|---|---|---|
| No mouse, no mousepad in the exe | The build only collected `assets_lib`; `assets_shared` and `键盘鼠标动作` never made it in | Both folders added; the frozen build tops them up per file next to the exe |
| Assets read from the source folder | Paths used `__file__`, pointing at `_MEI` after packaging | All switched to `BASE` (the exe folder) |
| Wrong desk panel (wood over the legs, stool and sneakers) | `scene_lock` defaulted to `True`, stacking the 1.1.5 seated scene over the new sprite | Defaults to `False` plus a one-time migration |
| Fresh exe used default keyboard angle / pad position | No `config.json` on first run | A tuned factory config ships and is copied on first start |

### 5. Desk layout redo

| Problem | Cause | Now |
|---|---|---|
| Desk looked like a narrow plank slanting across the thighs | Old `desk_poly` was made for the seated character | `[[-12,58],[112,62],[112,112],[-12,112]]`: a 4° slope filling the bottom of the frame |
| Desk dragged askew by a 1.72× scale | Leftover from the old scene stack | Reset to 1.0, with a one-time `desk_layout_ver=1` migration |
| Mousepad / desk defaults differed from the source build | Those keys only existed in `config_girl.json` | `DEFAULT_CFG` carries the whole `pad_*` / `desk_*` / `kb_rot` / `scene_lock` set |

### 6. Desk "upper triangle not cut out" (EXE only)

| Problem | Cause | Now |
|---|---|---|
| Desk shrank to a narrow plank with gaps at the top corners | The cut-out image was laid out to the sprite width, narrower than the window | Stretch to the window width, keep the sprite's vertical scale |
| Triangle covered by wood on the texture path | That path used `QPainter.setClipPath`, unstable in a frozen build | Offscreen alpha compositing (`CompositionMode_DestinationIn`) |
| Fell back to a rectangular desk | Only the copy next to the exe was recognised | `_desk_file()` also looks inside `_MEIPASS\assets_shared\desk` |

### 7. Desk cut-out and EXE config (14:10)

| Problem | Cause | Now |
|---|---|---|
| The upper triangle was covered by wood again | Clipping used `setClipPath` | Clipping now uses `QRegion`; only `desk_poly` is painted, everything outside is transparent |
| The mousepad became a huge blue pad | `--slot girl` reads `config_girl.json`, but first run only copied `config.json`, so factory values applied (`pad_w=44`, −6°) | The seed writes both configs; the log reads `pad_w=21.50 cx=23.00 cy=80.00 rot=15.00` |
| No way to see which values were used | No diagnostic output | New 「Pad: window… sprite… ｜ pad_w… long edge…」 log line |

### 8. Floating letters and the editor (14:29)

| Problem | Cause | Now |
|---|---|---|
| No floating letters at all, in source or exe | To dodge "white blobs in the exe", `spawn_letter()` had been gutted to `return` and the letter branch of `_draw_particle()` deleted — the panel stayed, nothing ever appeared | Both restored; the white-blob issue is solved properly with pixel font sizes, font-family fallbacks and no outline. Verified in the exe: coloured O / M / C |
| 「Keyboard editor → Open slider editor」 did nothing in the exe (「tools_key_glow_editor.py not found」) | The editor is an external .py a packaged build does not have; `__file__` points at `_MEI` | New `--tool key_glow_editor` host entry: the exe starts another copy of itself, which imports the editor and runs `main()` in its own process (still a separate window). `hiddenimports` gained `tools_key_glow_editor` |
| The editor read and wrote the wrong folder in the exe | The editor and several tool scripts locate the project via `__file__`, which lands in `_MEI` | `tools_key_glow_editor` / `tools_gen_key_glow` / `tools_make_char_kit` / `tools_mouse_btn_frames` / `char_mode_standard` all check `sys.frozen` and use the exe folder |

## 9. Attachments

| File | Size | Notes |
|---|---|---|
| `MOCOAI_v1.1.6.exe` | 170.7 MB | Installer, next-next-finish |
| `MOCOAI_v1.1.6_test.exe` | 170.7 MB | Same installer renamed; test build for the update pipeline, version stays 1.1.6 |
| `MOCOAI_v1.1.6_目录版.zip` | 189.3 MB | Portable folder; unzip and run `MOCOAI.exe` |
| `MOCOAI_v1.1.6_portable.exe` | 186.9 MB | Single file, carry it on a USB stick |
| `MOCO-Desktop-Pet_v1.1.6_源码.zip` | 142.0 MB | Source, with five-language manuals |
| `MOCOAI_v1.1.6_网页上传版.zip` | 170.7 MB | The installer zipped, for web hosts or drives that reject .exe |
| `SHA256SUMS.txt` | 1 KB | SHA-256 checksums for every attachment |

> The package is bigger than 1.1.5 because `assets_shared` (14 wood textures + 6 desk patterns + scene.json) and `键盘鼠标动作` (mouse sprites, 13 mouse pads, keycaps) are now really inside the build — 1.1.5 shipped without them, hence "no mouse, empty desk".

> Version points: `APP_VERSION=1.1.6` in the app, `MyVer=1.1.6` in the installer, `VersionInfoVersion=1.1.6.0`, and the version row at the bottom of the menu — all four agree.
