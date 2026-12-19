# -*- mode: python ; coding: utf-8 -*-
# MOCO 桌宠 1.1.3 单文件版（onefile）打包脚本
# 跟目录版 MOCO_112.spec 用同一张排除表：不带 faster-whisper / cv2 / librosa / torch 这些 AIGC 大件，
# 所以产物只有一个 exe（约 100 MB），双击即跑；声音克隆、屏幕 OCR、音高分析这些要在装了依赖的环境里才有。
# 差别：这里 COLLECT 换成 EXE 带 bin，运行时会自解压到 %TEMP%\_MEIxxxx，首次启动多等几秒。
import os
import glob
import sys

APP = "pet.py"
NAME = "MOCOAI"

# ---- conda 布局的坑：pyexpat.pyd 依赖 Library\bin 里的 libexpat.dll ----
_base = getattr(sys, "base_prefix", sys.prefix)
_libbin = os.path.join(_base, "Library", "bin")
extra_binaries = []
if os.path.isdir(_libbin):
    os.environ["PATH"] = _libbin + os.pathsep + os.environ.get("PATH", "")
    try:
        os.add_dll_directory(_libbin)
    except Exception:
        pass
    for _pat in ("libexpat.dll", "libffi-*.dll", "sqlite3.dll", "zlib.dll", "liblzma.dll",
                 "libssl-*.dll", "libcrypto-*.dll"):
        for _p in glob.glob(os.path.join(_libbin, _pat)):
            extra_binaries.append((_p, "."))

BIG_EXCLUDES = [
    "faster_whisper", "ctranslate2", "onnxruntime", "av", "tokenizers", "huggingface_hub",
    "torch", "torchaudio", "torchvision", "transformers",
    "librosa", "numba", "llvmlite", "scipy", "sklearn", "scikit_learn",
    "soundfile", "audioread", "soxr", "pooch", "lazy_loader", "joblib",
    "cv2", "rapidocr", "rapidocr_onnxruntime", "pyclipper", "shapely",
    "matplotlib", "pandas", "pyarrow", "PIL.ImageQt",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
    "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtDesigner", "PySide6.QtCharts",
    "PySide6.QtMultimedia", "PySide6.QtDataVisualization",
]

datas = [
    ("voice_pack", "voice_pack"),
    ("voice_local", "voice_local"),
    ("icon_girl.png", "."),
    ("icon_girl.ico", "."),
    ("splash.png", "."),
    ("使用说明.md", "."),
    ("README.md", "."),
    ("CHANGELOG.md", "."),
    ("使用說明_繁體.md", "."),
    ("USER_GUIDE_EN.md", "."),
    ("USER_GUIDE_JA.md", "."),
    ("USER_GUIDE_KO.md", "."),
    ("README_EN.md", "."),
    ("RELEASE_NOTES_1.1.6.md", "."),
    ("RELEASE_NOTES_1.1.6_繁體.md", "."),
    ("RELEASE_NOTES_1.1.6_EN.md", "."),
    ("RELEASE_NOTES_1.1.6_JA.md", "."),
    ("RELEASE_NOTES_1.1.6_KO.md", "."),
    ("dl_whl.py", "."),
    ("资源占用说明.md", "."),
    ("config_girl.json", "."),
]
datas = [(d, t) for d, t in datas if os.path.exists(d)]

# 形象库逐文件收，跳过手工备份（*.bak* 有 60 MB+，单文件版里更不划算）
_skipped = 0
for _root, _dirs, _files in os.walk("assets_lib"):
    _dirs[:] = [d for d in _dirs if ".bak" not in d]
    for _fn in _files:
        if ".bak" in _fn or _fn.endswith((".psd", ".pyc")):
            _skipped += 1
            continue
        datas.append((os.path.join(_root, _fn), _root))
print("形象库跳过备份文件", _skipped, "个")

# 2026-12-19：固定场景（木纹桌面 / scene.json）和 键盘鼠标动作（鼠标 / 鼠标垫 / 键帽）
# 单文件版原来也没收，解包后 BASE 下面没有这些图，画面里就会没鼠标、桌面发空
for _dir in ("assets_shared", "键盘鼠标动作"):
    if not os.path.isdir(_dir):
        print("!! 缺素材目录", _dir)
        continue
    for _root, _dirs, _files in os.walk(_dir):
        for _fn in _files:
            if ".bak" in _fn or _fn.endswith((".psd", ".pyc")):
                continue
            datas.append((os.path.join(_root, _fn), _root))

hiddenimports = [
    "edge_tts",
    "comtypes",
    "comtypes.client",
    "comtypes.stream",
    "numpy",
    "PySide6.QtSvg",
    "PySide6.QtNetwork",
    # 2026-12-19 v1.1.6：拖图 / 标准模式用的本地模块，函数内 import，静态扫不到
    "char_mode_standard",
    "tools_make_char_kit",
    "tools_gen_key_glow",
    "tools_key_glow_editor",  # 2026-12-19：飘字 / 键盘编辑器，exe 里靠 --tool 宿主进程 import 它
    "i18n_glow",
    "tools_mouse_btn_frames",
    "PIL",
    "PIL.Image",
    "PIL.ImageDraw",
    "PIL.ImageFilter",
]

a = Analysis(
    [APP],
    pathex=[],
    binaries=extra_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=BIG_EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon="icon_girl.ico" if os.path.exists("icon_girl.ico") else None,
    version="installer/version_info.txt",
)
