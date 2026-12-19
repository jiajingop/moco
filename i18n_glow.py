# -*- coding: utf-8 -*-
"""发光字母编辑器（tools_key_glow_editor.py）界面多语言：zh / hant / en / ja / ko

用法（编辑器里已经接好，一般不用自己调）：

    import i18n_glow as I18N
    I18N.install()                 # 钩住 Qt 的 setText / setTitle / setToolTip / addItem / QMessageBox
    label = QLabel("飘字大小")      # 照旧写中文，显示时自动换成当前语言

语言怎么定（优先级从高到低）：
    1) 命令行 --lang en / --lang=en
    2) 环境变量 MOCO_LANG
    3) 桌宠配置 config_girl.json / config.json 里的 "lang"（右键菜单「语言」改的就是它）
    4) zh

界面没翻译到的中文一律原样显示，不会变成空字符串。
"""

import os
import re
import sys
import json
from pathlib import Path

PET_DIR = Path(__file__).resolve().parent
LANGS = ("zh", "hant", "en", "ja", "ko")
LANG_NAMES = {"zh": "简体中文", "hant": "繁體中文", "en": "English", "ja": "日本語", "ko": "한국어"}

_CUR = {"v": None}

# zh -> 译文。顺序：繁体 / 英文 / 日文 / 韩文
_TBL = {
    "发亮字母 · 按主键盘的位置摆放": (
        "發亮字母 · 按主鍵盤的位置擺放",
        "Glowing letters · placed along the main keyboard",
        "光る文字 · メインキーボードの位置に合わせて配置",
        "빛나는 글자 · 메인 키보드 위치에 맞춰 배치",
    ),
    "显示人物立绘": ("顯示人物立繪", "Show character art", "キャラ立ち絵を表示", "캐릭터 일러스트 표시"),
    "键盘在人物下面（手压着键盘）": (
        "鍵盤在人物下面（手壓著鍵盤）",
        "Keyboard under the character (hand resting on it)",
        "キーボードはキャラの下（手がキーボードに乗る）",
        "키보드가 캐릭터 아래 (손이 키보드를 누름)",
    ),
    "键盘在画面里的位置和大小": (
        "鍵盤在畫面裡的位置和大小",
        "Keyboard position & size on canvas",
        "画面上のキーボードの位置と大きさ",
        "화면에서 키보드의 위치와 크기",
    ),
    "中心 X（%）": ("中心 X（%）", "Center X (%)", "中心 X（%）", "중심 X (%)"),
    "中心 Y（%）": ("中心 Y（%）", "Center Y (%)", "中心 Y（%）", "중심 Y (%)"),
    "旋转（度，0–360，正=顺时针）": (
        "旋轉（度，0–360，正=順時針）",
        "Rotation (°, 0–360, positive = clockwise)",
        "回転（度、0–360、正＝時計回り）",
        "회전 (도, 0–360, 양수 = 시계 방향)",
    ),
    "大小": ("大小", "Size", "大きさ", "크기"),
    "横向拉伸": ("橫向拉伸", "Stretch X", "横方向の伸縮", "가로 늘이기"),
    "纵向拉伸": ("縱向拉伸", "Stretch Y", "縦方向の伸縮", "세로 늘이기"),
    "斜切": ("斜切", "Shear", "斜め変形", "기울이기"),
    "左右微调（px）": ("左右微調（px）", "Nudge X (px)", "左右の微調整（px）", "좌우 미세 조정 (px)"),
    "上下微调（px）": ("上下微調（px）", "Nudge Y (px)", "上下の微調整（px）", "상하 미세 조정 (px)"),
    "🛡 进入管理员模式（解锁键盘位置 / 大小）": (
        "🛡 進入管理員模式（解鎖鍵盤位置 / 大小）",
        "🛡 Admin mode (unlock keyboard position / size)",
        "🛡 管理者モードに入る（キーボードの位置 / 大きさを解除）",
        "🛡 관리자 모드 (키보드 위치 / 크기 잠금 해제)",
    ),
    "示例按键": ("範例按鍵", "Sample key", "サンプルキー", "예시 키"),
    "生成图片（写进 config.json + 全部 PNG）": (
        "產生圖片（寫進 config.json + 全部 PNG）",
        "Generate images (write config.json + all PNGs)",
        "画像を生成（config.json と全 PNG を書き出し）",
        "이미지 생성 (config.json + 모든 PNG 기록)",
    ),
    "应用到桌面（只更新摆放）": (
        "套用到桌面（只更新擺放）",
        "Apply to desktop (placement only)",
        "デスクトップに適用（配置だけ更新）",
        "데스크톱에 적용 (배치만 갱신)",
    ),
    "应用并重启桌宠": (
        "套用並重新啟動桌寵",
        "Apply & restart the pet",
        "適用してペットを再起動",
        "적용 후 펫 재시작",
    ),
    "打开输出目录": ("開啟輸出目錄", "Open output folder", "出力フォルダを開く", "출력 폴더 열기"),
    "恢复默认摆放": ("恢復預設擺放", "Reset placement", "配置を初期値に戻す", "기본 배치로 복원"),
    "位置：拖滑杆、敲数字框（管理员模式下还可以直接用左键在左边画面上拖键盘）。\n"
    "颜色改完点「生成图片」才会写进 keys_glow\\config.json 并重出全部 PNG。": (
        "位置：拖滑桿、敲數字框（管理員模式下還可以直接用左鍵在左邊畫面上拖鍵盤）。\n"
        "顏色改完點「產生圖片」才會寫進 keys_glow\\config.json 並重出全部 PNG。",
        "Position: drag the sliders or type in the number boxes (in admin mode you can also drag the "
        "keyboard on the canvas with the left button).\nColors are written to keys_glow\\config.json "
        "and all PNGs are rebuilt only after you click “Generate images”.",
        "位置：スライダーをドラッグ、数値ボックスに入力（管理者モードでは左の画面で左ボタンで"
        "キーボードを直接ドラッグできます）。\n色は「画像を生成」を押したときに keys_glow\\config.json "
        "へ書き込まれ、全 PNG が作り直されます。",
        "위치: 슬라이더를 드래그하거나 숫자 상자에 입력 (관리자 모드에서는 왼쪽 화면에서 왼쪽 버튼으로 "
        "키보드를 직접 끌 수 있습니다).\n색은 “이미지 생성”을 눌러야 keys_glow\\config.json 에 기록되고 "
        "모든 PNG가 다시 만들어집니다.",
    ),
    "改完点「应用到桌面」才会写进文件；编辑过程中桌面不动、不卡。": (
        "改完點「套用到桌面」才會寫進檔案；編輯過程中桌面不動、不卡。",
        "Changes reach the file only after you click “Apply to desktop”; the desktop stays still "
        "and smooth while you edit.",
        "変更は「デスクトップに適用」を押したときにファイルへ書き込まれます。編集中デスクトップは"
        "動かず、重くなりません。",
        "변경 사항은 “데스크톱에 적용”을 눌러야 파일에 기록됩니다. 편집 중에는 데스크톱이 "
        "움직이지 않고 끊기지 않습니다.",
    ),
    "键帽 / 字母颜色（白字、黑字随你挑）": (
        "鍵帽 / 字母顏色（白字、黑字隨你挑）",
        "Key cap / letter colors (white or black text, your pick)",
        "キーキャップ / 文字の色（白文字・黒文字どちらでも）",
        "키캡 / 글자 색 (흰 글자, 검은 글자 원하는 대로)",
    ),
    "没按时：字母": ("沒按時：字母", "Released: letter", "未押下：文字", "누르지 않을 때: 글자"),
    "没按时：键面": ("沒按時：鍵面", "Released: key face", "未押下：キー面", "누르지 않을 때: 키 면"),
    "没按时：描边": ("沒按時：描邊", "Released: outline", "未押下：縁取り", "누르지 않을 때: 테두리"),
    "按下时：框 + 辉光": (
        "按下時：框 + 輝光",
        "Pressed: frame + glow",
        "押下時：枠 + 発光",
        "누를 때: 테두리 + 발광",
    ),
    "按下时：字母": ("按下時：字母", "Pressed: letter", "押下時：文字", "누를 때: 글자"),
    "填键面": ("填鍵面", "Fill key face", "キー面を塗る", "키 면 채우기"),
    "画键框": ("畫鍵框", "Draw key frame", "キーの枠を描く", "키 테두리 그리기"),
    "按下也印字母": ("按下也印字母", "Print letter when pressed", "押下時も文字を出す", "누를 때도 글자 표시"),
    "按下垫色浓淡": ("按下墊色濃淡", "Press tint strength", "押下時の下地色の濃さ", "눌렀을 때 바탕색 농도"),
    "键面不透明": ("鍵面不透明", "Key face opacity", "キー面の不透明度", "키 면 불투명도"),
    "点一下选颜色（改完预览立刻变，点「生成图片」才落盘）": (
        "點一下選顏色（改完預覽立刻變，點「產生圖片」才落盤）",
        "Click to pick a color (the preview updates at once; click “Generate images” to save)",
        "クリックで色を選択（プレビューは即反映、「画像を生成」で保存）",
        "클릭해서 색 선택 (미리보기는 즉시 바뀌고, “이미지 생성”을 눌러야 저장됩니다)",
    ),
    "一键套用这组颜色，预览立刻变": (
        "一鍵套用這組顏色，預覽立刻變",
        "Apply this color set in one click; the preview updates at once",
        "この配色をワンクリックで適用、プレビューは即反映",
        "이 색 조합을 한 번에 적용, 미리보기 즉시 반영",
    ),
    "白字 · 透明键帽": ("白字 · 透明鍵帽", "White text · clear cap", "白文字 · 透明キーキャップ", "흰 글자 · 투명 키캡"),
    "白框 · 黑字": ("白框 · 黑字", "White frame · black text", "白枠 · 黒文字", "흰 테두리 · 검은 글자"),
    "白框 · 白字": ("白框 · 白字", "White frame · white text", "白枠 · 白文字", "흰 테두리 · 흰 글자"),
    "黑框 · 白字": ("黑框 · 白字", "Black frame · white text", "黒枠 · 白文字", "검은 테두리 · 흰 글자"),
    "打字飘出来的字母（大小 / 颜色 / 翻转 / 位置）": (
        "打字飄出來的字母（大小 / 顏色 / 翻轉 / 位置）",
        "Letters floating out while typing (size / color / flip / position)",
        "タイピングで浮かぶ文字（大きさ / 色 / 反転 / 位置）",
        "타이핑할 때 떠오르는 글자 (크기 / 색 / 반전 / 위치)",
    ),
    "飘字大小": ("飄字大小", "Letter size", "浮かぶ文字の大きさ", "떠오르는 글자 크기"),
    "飘字颜色": ("飄字顏色", "Letter color", "浮かぶ文字の色", "떠오르는 글자 색"),
    "多色随机": ("多色隨機", "Random colors", "多色ランダム", "다색 랜덤"),
    "飘字左右（px）": ("飄字左右（px）", "Letter offset X (px)", "浮かぶ文字の左右（px）", "글자 좌우 (px)"),
    "飘字上下（px）": ("飄字上下（px）", "Letter offset Y (px)", "浮かぶ文字の上下（px）", "글자 상하 (px)"),
    "飘字大小写": ("飄字大小寫", "Letter case", "浮かぶ文字の大文字・小文字", "글자 대소문자"),
    "原样": ("原樣", "As typed", "そのまま", "입력한 그대로"),
    "大写 ABC": ("大寫 ABC", "UPPER ABC", "大文字 ABC", "대문자 ABC"),
    "小写 abc": ("小寫 abc", "lower abc", "小文字 abc", "소문자 abc"),
    "画面上显示这颗字（能直接拖）": (
        "畫面上顯示這顆字（能直接拖）",
        "Show this letter on the canvas (drag it directly)",
        "この文字を画面上に表示（そのままドラッグ可）",
        "화면에 이 글자 표시 (직접 끌 수 있음)",
    ),
    "左右翻转（镜像）": ("左右翻轉（鏡像）", "Flip horizontally (mirror)", "左右反転（ミラー）", "좌우 반전 (미러)"),
    "飘字统一用这个颜色（先把右边「多色随机」关掉）": (
        "飄字統一用這個顏色（先把右邊「多色隨機」關掉）",
        "Use this single color for letters (turn off “Random colors” on the right first)",
        "浮かぶ文字をこの一色に統一（右の「多色ランダム」を先にオフに）",
        "글자를 이 색 하나로 통일 (오른쪽 “다색 랜덤”을 먼저 끄세요)",
    ),
    "飘出来的字母用大写还是小写；中文/符号不受影响": (
        "飄出來的字母用大寫還是小寫；中文/符號不受影響",
        "Upper or lower case for floating letters; Chinese characters and symbols are unaffected",
        "浮かぶ英字を大文字にするか小文字にするか。漢字・記号には影響しません",
        "떠오르는 영문자를 대문자/소문자 중 무엇으로 표시할지. 한글·기호는 영향 없음",
    ),
    "把飘出来的字母画在左边画面上，按住它拖就是改「左右 / 上下」这两个数": (
        "把飄出來的字母畫在左邊畫面上，按住它拖就是改「左右 / 上下」這兩個數",
        "Draw the floating letter on the canvas; drag it to change the X / Y offsets",
        "浮かぶ文字を左の画面に描き、ドラッグすると「左右 / 上下」の値を変更",
        "떠오르는 글자를 왼쪽 화면에 표시하고, 끌면 좌우 / 상하 값을 바꿉니다",
    ),
    "飘字不用点「生成图片」，改完立刻写进 config，桌宠会自动跟着变。\n"
    "左边画面上那颗字母可以按住直接拖。": (
        "飄字不用點「產生圖片」，改完立刻寫進 config，桌寵會自動跟著變。\n"
        "左邊畫面上那顆字母可以按住直接拖。",
        "Floating letters need no “Generate images”: changes are written to the config at once and "
        "the pet follows automatically.\nYou can also press and drag the letter on the canvas.",
        "浮かぶ文字は「画像を生成」不要。変更はすぐ config に書き込まれ、ペットが自動で追従します。\n"
        "左の画面の文字は押したままドラッグできます。",
        "떠오르는 글자는 “이미지 생성” 없이 바로 config 에 기록되고 펫이 자동으로 따라갑니다.\n"
        "왼쪽 화면의 글자를 눌러 끌 수도 있습니다.",
    ),
    "飘出来的字母（按住拖）": (
        "飄出來的字母（按住拖）",
        "Floating letter (drag me)",
        "浮かぶ文字（ドラッグ）",
        "떠오르는 글자 (끌기)",
    ),
    "🔒 键盘的位置 / 大小只在管理员模式可改：点上面的「🛡 进入管理员模式」解锁": (
        "🔒 鍵盤的位置 / 大小只在管理員模式可改：點上面的「🛡 進入管理員模式」解鎖",
        "🔒 Keyboard position / size can only be changed in admin mode: click “🛡 Admin mode” above to unlock",
        "🔒 キーボードの位置 / 大きさは管理者モードでのみ変更可：上の「🛡 管理者モードに入る」で解除",
        "🔒 키보드 위치 / 크기는 관리자 모드에서만 변경 가능: 위의 “🛡 관리자 모드”를 눌러 잠금 해제",
    ),
    "👉 想挪键盘、改大小：先输口令进管理员模式；旋转 / 颜色 / 键帽 / 飘字不受影响": (
        "👉 想挪鍵盤、改大小：先輸口令進管理員模式；旋轉 / 顏色 / 鍵帽 / 飄字不受影響",
        "👉 To move or resize the keyboard: enter admin mode first; rotation / colors / caps / "
        "floating letters are not affected",
        "👉 キーボードを動かす・大きさを変えるには先に管理者モードへ。回転 / 色 / キーキャップ / "
        "浮かぶ文字はそのまま使えます",
        "👉 키보드를 옮기거나 크기를 바꾸려면 먼저 관리자 모드로 들어가세요. 회전 / 색 / 키캡 / "
        "떠오르는 글자는 그대로 사용할 수 있습니다",
    ),
    "🔒 键盘的位置 / 大小只在管理员模式可改": (
        "🔒 鍵盤的位置 / 大小只在管理員模式可改",
        "🔒 Keyboard position / size can only be changed in admin mode",
        "🔒 キーボードの位置 / 大きさは管理者モードでのみ変更可",
        "🔒 키보드 위치 / 크기는 관리자 모드에서만 변경 가능",
    ),
    "🔒 位置 / 大小已锁定（旋转、颜色、键帽、飘字照常调）": (
        "🔒 位置 / 大小已鎖定（旋轉、顏色、鍵帽、飄字照常調）",
        "🔒 Position / size locked (rotation, colors, caps and floating letters still work)",
        "🔒 位置 / 大きさはロック中（回転・色・キーキャップ・浮かぶ文字は通常どおり調整可）",
        "🔒 위치 / 크기 잠김 (회전, 색, 키캡, 떠오르는 글자는 그대로 조정 가능)",
    ),
    "✅ 位置 / 大小可以直接调：拖滑杆、敲数字，或在左边画面上左键拖键盘": (
        "✅ 位置 / 大小可以直接調：拖滑桿、敲數字，或在左邊畫面上左鍵拖鍵盤",
        "✅ Position / size are editable: drag the sliders, type numbers, or drag the keyboard on the canvas",
        "✅ 位置 / 大きさは直接変更可：スライダー、数値入力、または画面でキーボードをドラッグ",
        "✅ 위치 / 크기를 바로 조정할 수 있습니다: 슬라이더, 숫자 입력, 또는 화면에서 키보드 끌기",
    ),
    "找不到 tools_menu_trim.py，没法解锁": (
        "找不到 tools_menu_trim.py，沒法解鎖",
        "tools_menu_trim.py not found — cannot unlock",
        "tools_menu_trim.py が見つからず、解除できません",
        "tools_menu_trim.py 를 찾을 수 없어 잠금을 해제할 수 없습니다",
    ),
    "已进入管理员模式：键盘位置 / 大小可以改了（凭证在 .admin_token.json，下次打开编辑器仍然要口令）": (
        "已進入管理員模式：鍵盤位置 / 大小可以改了（憑證在 .admin_token.json，下次開啟編輯器仍然要口令）",
        "Admin mode on: keyboard position / size can be changed now (token in .admin_token.json; "
        "the editor still asks for the passcode next time)",
        "管理者モードに入りました：キーボードの位置 / 大きさを変更できます（証明は "
        ".admin_token.json、次回起動時もパスコードが必要）",
        "관리자 모드 진입: 키보드 위치 / 크기를 변경할 수 있습니다 (증표는 .admin_token.json, "
        "다음에 열 때도 비밀번호 필요)",
    ),
    "飘字挪到 左右 %d / 上下 %d px（已写进 config）": (
        "飄字挪到 左右 %d / 上下 %d px（已寫進 config）",
        "Letter moved to X %d / Y %d px (written to config)",
        "浮かぶ文字を 左右 %d / 上下 %d px へ移動（config に書き込み済み）",
        "글자를 좌우 %d / 상하 %d px 로 이동 (config 에 기록됨)",
    ),
    "键盘已经出画布了，这次不写盘——把它拖回画面里再松手": (
        "鍵盤已經出畫布了，這次不寫盤——把它拖回畫面裡再鬆手",
        "The keyboard is off the canvas, so nothing was saved — drag it back and release again",
        "キーボードが画面外に出たため保存しませんでした。画面内に戻してから離してください",
        "키보드가 화면 밖으로 나가 저장하지 않았습니다. 화면 안으로 다시 끌어 놓으세요",
    ),
    "键盘停在 左右 %.0f / 上下 %.0f px —— 停手 1.4 秒自动写进文件（也可以点「应用到桌面」）": (
        "鍵盤停在 左右 %.0f / 上下 %.0f px —— 停手 1.4 秒自動寫進檔案（也可以點「套用到桌面」）",
        "Keyboard at X %.0f / Y %.0f px — saved automatically 1.4 s after you stop (or click "
        "“Apply to desktop”)",
        "キーボードは 左右 %.0f / 上下 %.0f px —— 手を止めて 1.4 秒で自動保存（「デスクトップに適用」でも可）",
        "키보드 위치 좌우 %.0f / 상하 %.0f px — 손을 떼고 1.4초 뒤 자동 저장 (“데스크톱에 적용”도 가능)",
    ),
    "键盘跑到画布外面了，没写盘——把它拖回画面里再来": (
        "鍵盤跑到畫布外面了，沒寫盤——把它拖回畫面裡再來",
        "The keyboard went off the canvas, nothing was saved — drag it back and try again",
        "キーボードが画面外に出たため保存しませんでした。画面内に戻してやり直してください",
        "키보드가 화면 밖으로 나가 저장하지 않았습니다. 화면 안으로 다시 끌어 오세요",
    ),
    "写摆放失败": ("寫擺放失敗", "Failed to save placement", "配置の保存に失敗", "배치 저장 실패"),
    "键盘整块在画布外，写进去桌宠上会看不到键盘。\n先把它拖回画面里。": (
        "鍵盤整塊在畫布外，寫進去桌寵上會看不到鍵盤。\n先把它拖回畫面裡。",
        "The whole keyboard is outside the canvas; saving it would make it invisible on the pet.\n"
        "Drag it back onto the canvas first.",
        "キーボード全体が画面外にあり、保存するとペット上で見えなくなります。\n"
        "まず画面内に戻してください。",
        "키보드 전체가 화면 밖에 있어 저장하면 펫에서 보이지 않습니다.\n먼저 화면 안으로 끌어 오세요.",
    ),
    "摆放已写进 map.json + 整块键盘底图：左右 %.0f / 上下 %.0f px（重启桌宠后可见）": (
        "擺放已寫進 map.json + 整塊鍵盤底圖：左右 %.0f / 上下 %.0f px（重新啟動桌寵後可見）",
        "Placement written to map.json + the full keyboard image: X %.0f / Y %.0f px "
        "(visible after restarting the pet)",
        "配置を map.json とキーボード全体画像へ保存：左右 %.0f / 上下 %.0f px（ペット再起動後に反映）",
        "배치를 map.json + 키보드 전체 이미지에 저장: 좌우 %.0f / 상하 %.0f px (펫 재시작 후 반영)",
    ),
    "已应用摆放，正在重启桌宠……": (
        "已套用擺放，正在重新啟動桌寵……",
        "Placement applied, restarting the pet…",
        "配置を適用しました。ペットを再起動しています…",
        "배치를 적용했습니다. 펫을 재시작하는 중…",
    ),
    "重启失败": ("重新啟動失敗", "Restart failed", "再起動に失敗", "재시작 실패"),
    "生成失败": ("產生失敗", "Generation failed", "生成に失敗", "생성 실패"),
    "好了": ("好了", "Done", "完了", "완료"),
    "已重出 %d 颗键 + 整块键盘，参数写进 config.json": (
        "已重出 %d 顆鍵 + 整塊鍵盤，參數寫進 config.json",
        "Rebuilt %d keys + the full keyboard; settings written to config.json",
        "%d 個のキー + キーボード全体を作り直し、設定を config.json へ書き込みました",
        "%d 개 키 + 키보드 전체를 다시 만들고 설정을 config.json 에 기록했습니다",
    ),
    "界面语言": ("介面語言", "Interface language", "表示言語", "인터페이스 언어"),
}
_TR = {"hant": {}, "en": {}, "ja": {}, "ko": {}}
for _zh, _row in _TBL.items():
    for _i, _code in enumerate(("hant", "en", "ja", "ko")):
        _TR[_code][_zh] = _row[_i]


# ---------- 语言判定 ---------- #
def _norm(code):
    c = (code or "").strip().lower().replace("_", "-")
    alias = {"zh-cn": "zh", "zh-hans": "zh", "cn": "zh", "chs": "zh",
             "zh-tw": "hant", "zh-hk": "hant", "zh-hant": "hant", "tw": "hant", "cht": "hant",
             "jp": "ja", "japanese": "ja", "kr": "ko", "korean": "ko", "english": "en"}
    c = alias.get(c, c)
    return c if c in LANGS else "zh"


def _from_argv(argv=None):
    argv = list(sys.argv if argv is None else argv)
    for i, a in enumerate(argv):
        if a == "--lang" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--lang="):
            return a.split("=", 1)[1]
    return ""


def _from_cfg():
    for p in (PET_DIR / "config_girl.json", PET_DIR / "config.json"):
        try:
            v = json.loads(p.read_text(encoding="utf-8")).get("lang")
        except Exception:
            continue
        if v:
            return v
    return ""


def current():
    """当前界面语言代码（zh / hant / en / ja / ko），只算一次"""
    if _CUR["v"]:
        return _CUR["v"]
    _CUR["v"] = _norm(_from_argv() or os.environ.get("MOCO_LANG") or _from_cfg() or "zh")
    return _CUR["v"]


def set_lang(code):
    _CUR["v"] = _norm(code)
    return _CUR["v"]


# ---------- 翻译 ---------- #
_FMT = re.compile(r"%(?:[+\- 0#]*)(?:\d+)?(?:\.\d+)?[sdifuFeEgGxXoc]|%%")


def _build_pats(table):
    exact, pats = {}, []
    for zh, tr in table.items():
        if not _FMT.search(zh):
            exact[zh] = tr
            continue
        # 把每个格式符换成捕获组，译文里按顺序回填
        idx, pat = 0, ""
        for m in _FMT.finditer(zh):
            pat += re.escape(zh[idx:m.start()]) + "(.+?)"
            idx = m.end()
        pat += re.escape(zh[idx:])
        pats.append((re.compile("^" + pat + "$", re.S), tr, len(zh)))
    pats.sort(key=lambda x: -x[2])
    return exact, pats


_EXACT = {}
_PATS = {}
for _code, _table in _TR.items():
    _EXACT[_code], _PATS[_code] = _build_pats(_table)


def _fill(tr, groups):
    out, i, gi = [], 0, 0
    for m in _FMT.finditer(tr):
        out.append(tr[i:m.start()])
        if m.group(0) == "%%":
            out.append("%")
        else:
            out.append(groups[gi] if gi < len(groups) else m.group(0))
            gi += 1
        i = m.end()
    out.append(tr[i:])
    return "".join(out)


def T(s):
    """把一句中文换成当前语言；没收录的原样返回"""
    if not isinstance(s, str) or not s:
        return s
    code = current()
    if code == "zh":
        return s
    hit = _EXACT.get(code, {}).get(s)
    if hit is not None:
        return hit
    for rx, tr, _n in _PATS.get(code, ()):
        m = rx.match(s)
        if m:
            return _fill(tr, list(m.groups()))
    return s


tr = T       # 短名字，方便调用


# ---------- 挂到 Qt 上 ---------- #
_PATCHED = {"v": False}
_ORIG = {}          # (类, 方法名) -> 原始实现，切换语言时用原文重刷


def _orig_for(w, name):
    for c in type(w).__mro__:
        f = _ORIG.get((c, name))
        if f is not None:
            return f
    return None


def install(app=None):
    """钩住 Qt 的文本 setter：照旧写中文，显示时按当前语言替换；并记住中文原文供切换语言"""
    if _PATCHED["v"]:
        return current()
    from PySide6.QtWidgets import (QLabel, QPushButton, QCheckBox, QRadioButton, QGroupBox,
                                  QComboBox, QMessageBox, QWidget)

    def wrap1(cls, name):
        orig = getattr(cls, name, None)
        if orig is None:
            return
        _ORIG[(cls, name)] = orig

        def patched(self, text, *a, **k):
            try:
                if isinstance(text, str):
                    src = getattr(self, "_i18n_src", None)
                    if src is None:
                        src = {}
                        self._i18n_src = src
                    src[name] = text
            except Exception:
                pass
            return orig(self, T(text), *a, **k)

        setattr(cls, name, patched)

    for cls, name in ((QLabel, "setText"), (QPushButton, "setText"), (QCheckBox, "setText"),
                      (QRadioButton, "setText"), (QGroupBox, "setTitle"),
                      (QWidget, "setWindowTitle"), (QWidget, "setToolTip")):
        wrap1(cls, name)

    # 下拉框：文本 + userData 两参版本要保住 userData
    _add = QComboBox.addItem
    _ORIG[(QComboBox, "addItem")] = _add

    def add_item(self, *a, **k):
        if a:
            a = list(a)
            if isinstance(a[0], str):
                try:
                    self._i18n_items = list(getattr(self, "_i18n_items", [])) + [a[0]]
                except Exception:
                    pass
                a[0] = T(a[0])
        return _add(self, *a, **k)

    QComboBox.addItem = add_item

    _adds = QComboBox.addItems
    _ORIG[(QComboBox, "addItems")] = _adds

    def add_items(self, items):
        try:
            self._i18n_items = list(getattr(self, "_i18n_items", [])) + [x for x in items]
        except Exception:
            pass
        return _adds(self, [T(x) if isinstance(x, str) else x for x in items])

    QComboBox.addItems = add_items

    _sit = QComboBox.setItemText
    _ORIG[(QComboBox, "setItemText")] = _sit

    def set_item_text(self, i, text):
        try:
            items = list(getattr(self, "_i18n_items", []))
            while len(items) <= i:
                items.append("")
            if isinstance(text, str):
                items[i] = text
            self._i18n_items = items
        except Exception:
            pass
        return _sit(self, i, T(text))

    QComboBox.setItemText = set_item_text

    # 弹窗：QMessageBox.information(self, 标题, 正文)
    for name in ("information", "warning", "critical", "question"):
        orig = getattr(QMessageBox, name, None)
        if orig is None:
            continue

        def make(orig):
            def patched(*a, **k):
                a = list(a)
                if len(a) >= 3:
                    a[1] = T(a[1])
                    a[2] = T(a[2])
                elif len(a) == 2:
                    a[0] = T(a[0])
                    a[1] = T(a[1])
                return orig(*a, **k)

            return patched

        setattr(QMessageBox, name, make(orig))

    _PATCHED["v"] = True
    return current()


def retranslate(root=None):
    """换语言后按中文原文重刷一遍现有控件（标题 / 标签 / 按钮 / 提示 / 下拉条目）"""
    if root is None:
        return current()
    from PySide6.QtWidgets import QWidget
    targets = [root] + list(root.findChildren(QWidget))
    for w in targets:
        src = getattr(w, "_i18n_src", None)
        if src:
            for name, zh in list(src.items()):
                f = _orig_for(w, name)
                if f is not None:
                    try:
                        f(w, T(zh))
                    except Exception:
                        pass
        items = getattr(w, "_i18n_items", None)
        if items:
            f = _orig_for(w, "setItemText")
            if f is not None:
                for i, zh in enumerate(items):
                    try:
                        f(w, i, T(zh) if isinstance(zh, str) else zh)
                    except Exception:
                        pass
    return current()


def translate_tree(root=None):
    """把「构造时就带文字」的控件也翻译一遍（QLabel("字") / QGroupBox("标题") 不走 setText）

    同时把中文原文记下来，之后切换语言能按原文重刷。
    """
    if root is None:
        return current()
    from PySide6.QtWidgets import (QWidget, QLabel, QPushButton, QCheckBox, QRadioButton,
                                  QGroupBox)
    items = [root] + list(root.findChildren(QWidget))
    for w in items:
        pairs = []
        if isinstance(w, (QLabel, QPushButton, QCheckBox, QRadioButton)):
            try:
                pairs.append(("setText", w.text()))
            except Exception:
                pass
        if isinstance(w, QGroupBox):
            try:
                pairs.append(("setTitle", w.title()))
            except Exception:
                pass
        if w is root:
            try:
                pairs.append(("setWindowTitle", w.windowTitle()))
            except Exception:
                pass
        for name, txt in pairs:
            if not isinstance(txt, str) or not txt or not re.search(r"[\u4e00-\u9fff]", txt):
                continue
            f = _orig_for(w, name)
            if f is None:
                continue
            try:
                src = getattr(w, "_i18n_src", None)
                if src is None:
                    src = {}
                    w._i18n_src = src
                src[name] = txt
                f(w, T(txt))
            except Exception:
                pass
    return current()


if __name__ == "__main__":
    print("当前语言：", current(), LANG_NAMES[current()])
    for k in ("飘字大小", "生成图片（写进 config.json + 全部 PNG）"):
        print(k, "->", T(k))
    if len(sys.argv) > 1 and sys.argv[1] in LANGS:
        set_lang(sys.argv[1])
        print("切换后：", T("飘字大小"))
