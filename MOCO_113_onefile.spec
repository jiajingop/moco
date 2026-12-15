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
    ("assets_lib", "assets_lib"),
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
    ("RELEASE_NOTES_1.1.3.md", "."),
    ("dl_whl.py", "."),
    ("资源占用说明.md", "."),
]
datas = [(d, t) for d, t in datas if os.path.exists(d)]

hiddenimports = [
    "edge_tts",
    "comtypes",
    "comtypes.client",
    "comtypes.stream",
    "numpy",
    "PySide6.QtSvg",
    "PySide6.QtNetwork",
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
