# -*- mode: python ; coding: utf-8 -*-
# MOCO 桌宠 1.1.2 onedir 打包脚本
# 打包规范照 1.1.1：PyInstaller 目录版(dist_exe\MOCOAI) + Inno Setup 安装程序
# 重库排除表照 1.1.1：1.1.1 的安装包只有 111 MB，说明它没带 faster-whisper / cv2 /
# librosa / torch / onnxruntime 这些 AIGC 大件（pet.py 里 whisper_model 的注释也写着
# “自带的 exe 里没打 faster-whisper，那就返回 None”），少了它们才能像 1.1.1 一样轻快。
import os
import glob
import sys

APP = "pet.py"
NAME = "MOCOAI"

# ---- conda 布局的坑：pyexpat.pyd 依赖 Library\bin 里的 libexpat.dll，PyInstaller 不会自动带 ----
# 不带就会弹 “DLL load failed while importing pyexpat：找不到指定的模块”。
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
    # 语音识别 / 克隆引擎（按 1.1.1 的做法：不进 exe，走 engine 子进程装）
    "faster_whisper", "ctranslate2", "onnxruntime", "av", "tokenizers", "huggingface_hub",
    "torch", "torchaudio", "torchvision", "transformers",
    # 音频分析链（librosa -> numba -> llvmlite(+scipy) 会拖进 400 MB）
    "librosa", "numba", "llvmlite", "scipy", "sklearn", "scikit_learn",
    "soundfile", "audioread", "soxr", "pooch", "lazy_loader", "joblib",
    # 图像 / OCR / 数据处理
    "cv2", "rapidocr", "rapidocr_onnxruntime", "pyclipper", "shapely",
    "matplotlib", "pandas", "pyarrow", "PIL.ImageQt",
    # 用不到的 Qt 模块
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
    ("RELEASE_NOTES_1.1.5.md", "."),
    ("RELEASE_NOTES_1.1.5_繁體.md", "."),
    ("RELEASE_NOTES_1.1.5_EN.md", "."),
    ("RELEASE_NOTES_1.1.5_JA.md", "."),
    ("RELEASE_NOTES_1.1.5_KO.md", "."),
    ("dl_whl.py", "."),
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
    [],
    exclude_binaries=True,
    name=NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    version='installer/version_info.txt',
    icon="icon_girl.ico" if os.path.exists("icon_girl.ico") else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=NAME,
)
