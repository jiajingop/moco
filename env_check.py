# -*- coding: utf-8 -*-
"""环境与模型检测面板

上面两个大模块：环境（运行库）、模型（权重）；每个条目一行，能勾选；
右上角三个按钮：检测 / 停止 / 安装勾选。
检测只读不写，安装按勾选串行执行，随时能停。
"""
import glob
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QProgressBar, QTextEdit, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout)

FROZEN = bool(getattr(sys, "frozen", False))
BASE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
ENGINE = BASE / "engine"                    # 安装时联网装出来的便携环境
RUNTIME = BASE / "runtime"                  # 安装包带来的 python-embed.zip + get-pip.py
VENV_CANDS = [ENGINE / "python.exe",                          # 全功能版（便携环境）
              BASE / ".venv" / "Scripts" / "python.exe"]      # 源码版
VENV_PY = next((p for p in VENV_CANDS if p.exists()), VENV_CANDS[-1])
# 打包版没有 .venv 时为空，得先把 engine 展开出来（见 ensure_engine）
PY = str(VENV_PY) if VENV_PY.exists() else ("" if FROZEN else sys.executable)
MODELS = BASE / "models"
HF_HUB = Path.home() / ".cache" / "huggingface" / "hub"
PIP_MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"
CUDA_INDEX = "https://download.pytorch.org/whl/cu128"
# pip 自己的下载缓存（大 whl 有时会先落到这里，再解到 pip-unpack-*）
PIP_CACHE = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "pip" / "cache"

# ── 依赖/模型专用的「联网小门」 ────────────────────────────────────────
# 它只放行本面板里的下载（pip、便携 Python、模型权重、ollama pull），
# 跟主程序那颗「联网」灯完全独立：
#   · 主程序断网 → 面板照样能装（小门开着就行）
#   · 这个小门关掉 → 面板一律不联网，其它功能仍按主程序那颗灯走
# 默认是开的；状态记在 config_girl.json 的 env_net 里。
NET_DOOR = {"on": True}
# 面板是否正在装东西：主程序退出、面板关闭时要靠它拦一下，避免装一半被砍
BUSY = {"on": False}


def env_net_on():
    return bool(NET_DOOR.get("on", True))


def _door_closed(log, what=""):
    """小门关着时的统一说法（返回 True 表示已经拦下了）"""
    if env_net_on():
        return False
    if log:
        log("✘ 面板联网关着，%s不会下载。要装就先把界面上的「依赖联网」点开" % (what or ""))
    return True


def python_exe():
    """现在能拿哪个 python 去 pip 装东西（engine 优先，其次 .venv）"""
    for c in VENV_CANDS:
        try:
            if c.exists():
                return str(c)
        except Exception:
            pass
    return "" if FROZEN else sys.executable


def engine_installed():
    return (ENGINE / "python.exe").exists() and (ENGINE / "Lib" / "site-packages" / "pip").exists()


PY_EMBED_URL = "https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip"
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"


def _download(url, dst, log=None, timeout=180):
    """下载到 dst；成功返回 True。"""
    if _door_closed(log, "这个文件"):
        return False
    try:
        import urllib.request
        if log:
            log("· 正在下载 %s …" % url.rsplit("/", 1)[-1])
        dst.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=timeout) as r, open(dst, "wb") as f:
            shutil.copyfileobj(r, f)
        ok = dst.exists() and dst.stat().st_size > 1000
        if log and not ok:
            log("✘ 下载回来的文件不对（可能被网关拦了）")
        return ok
    except Exception as e:
        if log:
            log("✘ 下载失败：%s" % str(e)[:90])
        return False


def _download_prog(url, dst, log=None, label="", timeout=60):
    """大文件下载：边走边报百分比（面板实时行 + 代码墙都看得到）"""
    if _door_closed(log, "这个文件"):
        return False
    try:
        import urllib.request
        dst.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 MOCOAI"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            t0 = time.time()
            with open(dst, "wb") as f:
                while True:
                    buf = r.read(262144)
                    if not buf:
                        break
                    f.write(buf)
                    got += len(buf)
                    sp = got / max(0.001, time.time() - t0)
                    if total > 0:
                        _emit_prog(int(got * 100 / total),
                                   "%s　%.1f / %.1f MB　%.1f MB/s" % (
                                       label or "下载", got / 1048576.0,
                                       total / 1048576.0, sp / 1048576.0))
                    else:
                        _emit_prog(-1, "%s　已收 %.1f MB　%.1f MB/s" % (
                            label or "下载", got / 1048576.0, sp / 1048576.0))
        ok = dst.exists() and dst.stat().st_size > 1000000
        if log and not ok:
            log("✘ 下回来的文件不对（可能被网关拦了）")
        return ok
    except Exception as e:
        if log:
            log("✘ 下载失败：%s" % str(e)[:90])
        return False


def ensure_engine(log=None):
    """展开便携 Python 并装上 pip —— 之后面板里就能联网装所有东西。

    安装包装的时候已经跑过一遍（准备环境.bat），这里再跑只是兜底：
    缺 zip 就联网下，缺 get-pip 就联网下，起不来就把原因说清楚。
    """
    if engine_installed():
        return True
    try:
        RUNTIME.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    z = RUNTIME / "python-embed.zip"
    if not z.exists():
        if log:
            log("· 包里没带 Python 压缩包，改成在线下载（8MB）")
        if not _download(PY_EMBED_URL, z, log):
            if log:
                log("✘ 下不到 Python：先查网络 / 代理 / 公司网关")
            return False
    try:
        if log:
            log("· 正在展开便携 Python…")
        ENGINE.mkdir(parents=True, exist_ok=True)
        import zipfile
        with zipfile.ZipFile(z) as zf:
            zf.extractall(ENGINE)
        (ENGINE / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)
        try:
            (ENGINE / "python310._pth").write_text(
                "python310.zip\n.\nLib\\site-packages\nimport site\n", encoding="ascii")
        except Exception:
            pass
    except Exception as e:
        if log:
            log("✘ 解压失败：%s（多半是杀毒软件拦了）" % str(e)[:90])
        return False

    exe = ENGINE / "python.exe"
    if not exe.exists():
        if log:
            log("✘ 解压完没看到 python.exe")
        return False
    got, err = _run_py_json(
        exe, "import json,sys\nprint('RESULT'+json.dumps({'v':sys.version.split()[0]}))", timeout=90)
    if got is None:
        if log:
            log("✘ 便携 Python 起不来：%s（多半缺 VC++ 运行库，或被杀软拦）" % (err or ""))
        return False
    if log:
        log("· 便携 Python %s 就绪" % got.get("v"))

    gp = RUNTIME / "get-pip.py"
    if not gp.exists():
        if not _download(GET_PIP_URL, gp, log):
            gp = None
    has_pip = False
    try:
        r = subprocess.run([str(exe), "-m", "pip", "-V"], capture_output=True, text=True,
                           timeout=90, creationflags=0x08000000)
        has_pip = r.returncode == 0 and "pip" in (r.stdout or "")
    except Exception:
        has_pip = False
    if not has_pip:
        if gp is not None and gp.exists():
            if log:
                log("· 正在给便携 Python 装 pip（要联网，十几秒）…")
            try:
                subprocess.run([str(exe), str(gp), "--no-warn-script-location"],
                               cwd=str(ENGINE), timeout=900,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               creationflags=0x08000000)
            except Exception:
                pass
        elif log:
            log("✘ 没有 get-pip.py，也下不到（网络问题）")
    ok = engine_installed()
    if log:
        log("✔ 运行环境就绪，下面勾什么都能装" if ok
            else "✘ pip 没装上（网络或杀软），可以改用右上「一键BAT」")
    return ok


DARK = """
QDialog { background: #1b1d24; }
QTreeWidget { background: #22252e; color: #e7e9f0; border: 1px solid #333744;
              border-radius: 8px; font-size: 13px; }
QTreeWidget::item { height: 30px; }
QTreeWidget::indicator { width: 18px; height: 18px; }
QLabel { color: #cfd3de; font-size: 13px; }
QTextEdit { background: #15171d; color: #9fe0b0; border: 1px solid #333744;
            border-radius: 8px; font-size: 12px; }
QPushButton { background: #2d3140; color: #e7e9f0; border: 1px solid #3b4050;
              border-radius: 7px; padding: 6px 14px; font-size: 13px; }
QPushButton:hover { background: #3a4054; }
QPushButton:pressed { background: #242835; }
QPushButton#go { background: #b0436f; border-color: #c95584; font-weight: 600; }
QPushButton#go:hover { background: #c35383; }
QPushButton#go2 { background: #2f6fa8; border-color: #3b86c4; font-weight: 600; }
QPushButton#go2:hover { background: #397fbe; }
QPushButton#del { background: #3a2b2b; border-color: #6b4444; color: #e8b4b4; }
QPushButton#del:hover { background: #4a3333; }
"""


_MOD_CACHE = {}


def _probe(mods, force=False):
    """用「真正在 pip 的那个 python」去查模块在不在。

    打包版里包都装在 engine\\Lib\\site-packages，冻结进程的 sys.path 根本看不到它们，
    所以必须开子进程问 engine —— 否则会出现「pip 返回码 0 装成功，检测永远红」。
    """
    mods = list(dict.fromkeys(mods))
    if not force and all(m in _MOD_CACHE for m in mods):
        return _MOD_CACHE
    py = python_exe()
    if py:
        code = ("import importlib.util,json\n"
                "out={}\n"
                "for m in %r:\n"
                "    try:\n"
                "        out[m]=importlib.util.find_spec(m) is not None\n"
                "    except Exception:\n"
                "        out[m]=False\n"
                "print('RESULT'+json.dumps(out))\n") % (mods,)
        try:
            r = subprocess.run([py, "-c", code], capture_output=True, text=True,
                               timeout=120, creationflags=0x08000000)
            for ln in (r.stdout or "").splitlines():
                if ln.startswith("RESULT"):
                    _MOD_CACHE.update(json.loads(ln[6:]))
                    break
        except Exception:
            pass
    for m in mods:                       # 探不到的退回本进程判断
        if m not in _MOD_CACHE:
            try:
                _MOD_CACHE[m] = importlib.util.find_spec(m) is not None
            except Exception:
                _MOD_CACHE[m] = False
    return _MOD_CACHE


def _has_mod(name):
    return bool(_probe([name]).get(name))


def _run_py_json(py, code, timeout=180):
    """让指定 python 跑一段代码，取它打的 RESULT{...}"""
    try:
        r = subprocess.run([py, "-c", code], capture_output=True, text=True,
                           timeout=timeout, creationflags=0x08000000)
        for ln in (r.stdout or "").splitlines():
            if ln.startswith("RESULT"):
                return json.loads(ln[6:]), ""
        err = ((r.stderr or "").strip().splitlines() or [""])[-1][:80]
        return None, err
    except Exception as e:
        return None, str(e)[:80]


def _dir_size_mb(p):
    try:
        t = 0
        for f in Path(p).rglob("*"):
            if f.is_file():
                t += f.stat().st_size
        return t / 1024 / 1024
    except Exception:
        return 0.0


def _has_weight(p):
    try:
        return Path(p).exists() and any(Path(p).rglob("*.safetensors")) or any(Path(p).rglob("*.bin"))
    except Exception:
        return False


# ---------------- 检测表 ----------------
# 每项：(分组, 名字, 检测函数, 修复命令（None=只能手动）, 说明)
def _chk_engine_env():
    """下载环境本身：便携 Python + pip 有没有、能不能跑（面板只认两个返回值）"""
    py = python_exe()
    if not py:
        return False, _T("还没展开（装的时候会自动展开，也能点这里补）")
    d, err = _run_py_json(py, (
        "import sys,json,subprocess\n"
        "d={'v':sys.version.split()[0],'pip':'','path':sys.executable}\n"
        "try:\n"
        "    r=subprocess.run([sys.executable,'-m','pip','--version'],capture_output=True,text=True,timeout=60)\n"
        "    t=(r.stdout or '').strip().split()\n"
        "    d['pip']=t[1] if len(t)>1 else ''\n"
        "except Exception:\n"
        "    pass\n"
        "print('RESULT'+json.dumps(d))\n"), timeout=120)
    if not d:
        return False, _T("python 起不来：%s") % (err or _T("未知"))
    ok = bool(d.get("pip"))
    if ok:
        return True, "Python %s / pip %s" % (d.get("v"), d["pip"])
    return False, _T("Python %s 在，但没有 pip（点安装补上）") % d.get("v")


def _chk_torch():
    """装了就能跑（CPU 也能跑），CUDA 用不上只在文字里提一句，不标红。"""
    py = python_exe()
    if py:
        d, err = _run_py_json(py, (
            "import json\n"
            "d={}\n"
            "try:\n"
            "    import torch\n"
            "    d['v']=torch.__version__\n"
            "    d['cuda']=bool(torch.cuda.is_available())\n"
            "    d['gpu']=torch.cuda.get_device_name(0)[:30] if d['cuda'] else ''\n"
            "except Exception as e:\n"
            "    d['err']=str(e)[:60]\n"
            "print('RESULT'+json.dumps(d))\n"), timeout=300)
        if d is None:
            return False, _T("torch 起不来：%s") % (err or _T("未知"))
        if d.get("err") or not d.get("v"):
            return False, _T("还没装 torch（点安装，约 2.5GB）")
        if d.get("cuda"):
            return True, _T("torch %s（CUDA 可用 %s）") % (d["v"], d.get("gpu"))
        return True, _T("torch %s 能跑；CUDA 没用上（纯 CPU，慢些，想修点安装）") % d["v"]
    try:
        import torch
        v = torch.__version__
        if torch.cuda.is_available():
            return True, _T("torch %s（CUDA 可用 %s）") % (v, torch.cuda.get_device_name(0)[:30])
        return True, _T("torch %s 能跑；CUDA 没用上（纯 CPU，慢些）") % v
    except Exception:
        return False, _T("还没装 torch（点安装，约 2.5GB）")


def _chk_audio():
    ok = _has_mod("torchaudio") and _has_mod("soundfile")
    return ok, _T("语音读写 %s") % (_T("就绪") if ok else _T("缺 torchaudio / soundfile"))


def _chk_all():
    """关键件齐了就绿；缺的只是训练/界面类附属包，也照样算能用。"""
    key = ["f5_tts", "vocos", "x_transformers", "ema_pytorch", "hydra",
           "faster_whisper", "edge_tts", "soundfile", "soundcard", "transformers"]
    nice = ["gradio", "datasets", "librosa", "einx", "tqdm", "matplotlib"]
    d = _probe(key + nice)
    miss_key = [n for n in key if not d.get(n)]
    miss_nice = [n for n in nice if not d.get(n)]
    if not miss_key and not miss_nice:
        return True, _T("全部依赖 已装齐（和源码版一致）")
    if not miss_key:
        return True, _T("主要依赖齐了（少 %d 个附属包：%s）") % (
            len(miss_nice), " / ".join(miss_nice[:3]))
    return False, _T("还差关键 %d 项：%s（点安装补）") % (
        len(miss_key), " / ".join(miss_key[:4]))

def _chk_f5():
    """判据只有一个：f5_tts.api 能不能 import。能 import 就是能用，不挑细节。"""
    py = python_exe()
    if py:
        d, err = _run_py_json(py, (
            "import json\n"
            "d={'ok':0}\n"
            "try:\n"
            "    from f5_tts.api import F5TTS\n"
            "    d['ok']=1\n"
            "except Exception as e:\n"
            "    d['e']=str(e)[:70]\n"
            "print('RESULT'+json.dumps(d))\n"), timeout=600)
        if d and d.get("ok"):
            return True, _T("F5-TTS 运行库 可用（声音克隆就绪）")
        if d and d.get("e") and "No module named" not in d["e"]:
            return True, _T("F5-TTS 已装（自检提示：%s）") % d["e"]
    ok = _has_mod("f5_tts") and _has_mod("vocos")
    return ok, _T("F5-TTS 运行库 已装") if ok else _T("F5-TTS 还没装（点安装，会照源码版装齐）")

def _chk_whisper():
    ok = _has_mod("faster_whisper")
    return ok, _T("语音识别库 %s") % (_T("已装") if ok else _T("未装"))


def _chk_tf():
    ok = _has_mod("transformers")
    return ok, _T("transformers %s") % (_T("已装") if ok else _T("未装"))


def _chk_ffmpeg():
    p = shutil.which("ffmpeg")
    return bool(p), ("ffmpeg 就绪" if p else "PATH 里找不到 ffmpeg")


def _chk_qt():
    if FROZEN:
        return True, _T("界面库 PySide6 已内置（exe 自带，不用装）")
    ok = _has_mod("PySide6")
    return ok, _T("界面库 PySide6 %s") % (_T("已装") if ok else _T("未装"))


def _chk_pil():
    """Pillow（PIL）：拖图进来做去背 / 缩放收尾 / 键帽贴图要用；exe 里自带"""
    if FROZEN:
        return True, _T("图像库 Pillow 已内置（exe 自带，不用装）")
    ok = _has_mod("PIL") and _has_mod("PIL.Image")
    return ok, _T("图像库 Pillow %s") % (_T("已装") if ok else _T("未装（拖图进不来）"))


def _chk_f5w():
    ok = _has_weight(HF_HUB / "models--SWivid--F5-TTS")
    mb = _dir_size_mb(HF_HUB / "models--SWivid--F5-TTS") if ok else 0
    return ok, (_T("F5-TTS 权重 %.0f MB") % mb) if ok else _T("F5-TTS 权重没下（约 1.3GB）")


def _chk_whisperw():
    d = MODELS / "whisper"
    mb = _dir_size_mb(d)
    return mb > 20, ("whisper 权重 %.0f MB" % mb) if mb > 20 else "whisper 权重没下"


def _chk_model(name, label, need_gb=3.0):
    d = MODELS / name
    mb = _dir_size_mb(d)
    ok = mb > need_gb * 1024 * 0.6
    return ok, ("%s %.1f GB" % (label, mb / 1024)) if ok else _T("%s 没下完（%.1f GB）") % (label, mb / 1024)


OLLAMA_SETUP_URL = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_TAGS = {}      # 面板条目名 -> ollama tag（删模型时要用）
OLLAMA_SIZE = {}      # tag -> 大约多少 GB


def ollama_exe():
    """找这台机器上的 ollama（PATH、用户目录、Program Files 都看）"""
    cands = [shutil.which("ollama")]
    la = os.environ.get("LOCALAPPDATA") or ""
    if la:
        cands.append(str(Path(la) / "Programs" / "Ollama" / "ollama.exe"))
    cands.append(r"C:\Program Files\Ollama\ollama.exe")
    for c in cands:
        try:
            if c and Path(c).exists():
                return str(c)
        except Exception:
            pass
    return None


def _ollama_models():
    """ollama list 里的模型名（没装 ollama 就空集）"""
    exe = ollama_exe()
    if not exe:
        return set()
    try:
        r = subprocess.run([exe, "list"], capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace",
                           creationflags=0x08000000)
        out = set()
        for ln in (r.stdout or "").splitlines()[1:]:
            sp = ln.split()
            if sp:
                out.add(sp[0].strip())
        return out
    except Exception:
        return set()


def _ollama_ver():
    """(exe 路径, 版本文字)"""
    exe = ollama_exe()
    if not exe:
        return None, ""
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=40,
                           creationflags=0x08000000)
        out = (r.stdout or "") + "\n" + (r.stderr or "")
        ver = ""
        for ln in out.splitlines():          # 只要带 version 的那行，别把 Warning 带进来
            ln = ln.strip()
            if "version" in ln.lower() and "warning" not in ln.lower():
                ver = ln[:40]
                break
    except Exception:
        ver = ""
    return exe, ver


def _ollama_port_up():
    """11434 有没有在听（服务起没起）"""
    try:
        import socket
        s = socket.create_connection(("127.0.0.1", 11434), timeout=0.7)
        s.close()
        return True
    except Exception:
        return False


def _chk_ollama():
    exe, ver = _ollama_ver()
    if not exe:
        return False, _T("还没装 ollama（点安装，约 700MB；7B/14B/32B 全靠它跑）")
    if _ollama_port_up():
        return True, _T("ollama 就绪%s（服务在跑 11434）") % (("　" + ver) if ver else "")
    return True, _T("ollama 装了%s；服务没起（点安装会帮你起）") % (("　" + ver) if ver else "")


def _fix_ollama(log):
    """装 ollama（静默）并把 serve 拉起来 — 依赖库里的独立一项"""
    exe = ollama_exe()
    if not exe:
        dst = Path(tempfile.gettempdir()) / "OllamaSetup.exe"
        log("下载 ollama 安装包（约 700MB，右下角进度条会动）…")
        if not _download_prog(OLLAMA_SETUP_URL, dst, log, label="ollama 安装包", timeout=1200):
            log("  也可以手动装：https://ollama.com/download/windows")
            return 1
        log("静默安装 ollama（不弹窗，进度看上面的进度条 / 代码墙）…")
        target = Path(os.environ.get("LOCALAPPDATA") or
                      str(Path.home())) / "Programs" / "Ollama"
        stop = {"v": False}
        TOTAL_MB = 1350.0                 # 解压完约 1.3GB，用来估百分比

        def _watch_unpack():
            while not stop["v"]:
                mb = _dir_size_mb(target)
                pct = max(0, min(99, int(mb * 100 / TOTAL_MB)))
                _emit_prog(pct, "解压 ollama　%.0f / %.0f MB" % (mb, TOTAL_MB))
                time.sleep(0.6)

        threading.Thread(target=_watch_unpack, daemon=True).start()
        try:
            # /VERYSILENT：连进度窗口都不弹，全看面板和代码墙
            _run_stream([str(dst), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                        log, timeout=1800)
        except Exception as e:
            log("✘ 安装失败：%s" % str(e)[:80])
        finally:
            stop["v"] = True
        for _ in range(45):
            time.sleep(2)
            exe = ollama_exe()
            if exe:
                break
        if not exe:
            log("✘ 装完没找到 ollama.exe，重开面板/程序再试")
            return 1
        log("✔ ollama 装好了：%s" % exe)
    if not _ollama_port_up():
        log("拉起 ollama 服务（后台常驻）…")
        try:
            subprocess.Popen([exe, "serve"], creationflags=0x08000000,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            log("服务没起：%s" % str(e)[:70])
        for _ in range(30):
            time.sleep(1)
            if _ollama_port_up():
                break
    log("✔ ollama 服务在跑（127.0.0.1:11434）" if _ollama_port_up()
        else "服务还没起来，重开程序会再试一次")
    return 0


def _chk_ol(tag, label, gb):
    if not ollama_exe():
        return False, _T("%s 没下（这台还没装 ollama，点安装会先装它）") % label
    got = _ollama_models()
    base = tag.split(":")[0]
    for n in got:
        if n == tag or n == base + ":latest":
            return True, _T("%s 已有（ollama %s）") % (label, n)
    return False, _T("%s 没下（约 %.0f GB）") % (label, gb)


def _ollama_pull(tag, log=None):
    """用本地 API 拉模型：ollama 的命令行在管道里一句进度都不吐，
    只有 /api/pull 的流里有真实字节数，才能算百分比。"""
    import json as _j
    import urllib.request as _u
    if _door_closed(log, "模型"):
        return 2
    try:
        req = _u.Request("http://127.0.0.1:11434/api/pull",
                         data=_j.dumps({"model": tag, "stream": True}).encode(),
                         headers={"Content-Type": "application/json"})
        t_last = 0.0
        with _u.urlopen(req, timeout=3600) as r:     # 按块超时，别让慢网一秒一秒算总账
            for raw in r:
                try:
                    d = _j.loads((raw or b"").decode("utf-8", "ignore") or "{}")
                except Exception:
                    continue
                if d.get("error"):
                    if log:
                        log("✘ ollama：%s" % str(d["error"])[:120])
                    return 1
                stt = (d.get("status") or "").strip()
                comp = int(d.get("completed") or 0)
                tot = int(d.get("total") or 0)
                now = time.time()
                if now - t_last >= 0.4:          # 别刷太密，墙和面板都受不了
                    t_last = now
                    if tot > 0:
                        pct = max(0, min(100, int(comp * 100 / tot)))
                        _emit_prog(pct, "ollama %s\u3000%s\u3000%.0f / %.0f MB"
                                   % (tag, stt, comp / 1048576.0, tot / 1048576.0))
                    else:
                        _emit_prog(-1, "ollama %s\u3000%s" % (tag, stt or "准备中"))
                if stt == "success":
                    _emit_prog(100, "ollama %s 下好了" % tag)
                    if log:
                        log("✔ ollama %s 下好了" % tag)
                    return 0
        return 0
    except Exception as e:
        if log:
            log("✘ ollama 拉取断了：%s（再点一次会接着下）" % str(e)[:110])
        return 1


def _fix_ol(tag, gb):
    """没 ollama 就先静默装 ollama，再 pull；pull 断了重点一次会接着下"""

    def run(log):
        if not ollama_exe() or not _ollama_port_up():
            log("先把 ollama 装好/叫起来（有进度，不弹窗）…")
            if _fix_ollama(log) != 0:
                return False
        log("开始拉 %s（约 %.0f GB，断了再点一次会接着下）" % (tag, gb))
        return _ollama_pull(tag, log) == 0

    return run


# 每个模型权重落在哪个目录（删模型时按这个找）
MODEL_PATHS = {
    "F5-TTS 克隆权重": lambda: HF_HUB / "models--SWivid--F5-TTS",
    "whisper 语音识别权重": lambda: MODELS / "whisper",
    "Qwen2.5-1.5B（本地大脑）": lambda: MODELS / "Qwen2.5-1.5B-Instruct",
    "DeepSeek-R1-1.5B": lambda: MODELS / "DeepSeek-R1-Distill-Qwen-1.5B",
    "Qwen2.5-3B-Instruct": lambda: MODELS / "Qwen2.5-3B-Instruct",
    "DeepSeek-R1-7B": lambda: MODELS / "DeepSeek-R1-Distill-Qwen-7B",
    "Qwen2.5-14B（HF 全量）": lambda: MODELS / "Qwen2.5-14B-Instruct",
    "DeepSeek-R1-14B（HF 全量）": lambda: MODELS / "DeepSeek-R1-Distill-Qwen-14B",
}


def model_path(name):
    f = MODEL_PATHS.get(name)
    try:
        return Path(f()) if f else None
    except Exception:
        return None


def safe_to_delete(p):
    """只允许删 models\\ 下面或 HF 缓存里的模型目录，别的一律不碰"""
    try:
        p = Path(p).resolve()
        roots = [MODELS.resolve(), HF_HUB.resolve()]
        if not any(str(p).lower().startswith(str(r).lower() + "\\") for r in roots):
            return False
        return p.name.lower().startswith(("qwen", "deepseek", "whisper", "models--swivid"))
    except Exception:
        return False

def _live_pet():
    """拿到「正在跑的那个 pet 模块」——不是 import 出来的副本。

    直接跑 pet.py 时它叫 __main__；先前这里写的是 `import pet`，会把这
    两万行再执行一遍得到另一个 pet（LANG 默认 zh），面板就永远中文。
    """
    import sys
    for name in ("__main__", "pet"):
        m = sys.modules.get(name)
        if m is None:
            continue
        try:
            if hasattr(m, "TR") and hasattr(m, "LANG"):
                return m
        except Exception:
            continue
    return None


def _T(s):
    """界面文字走桌宠同一张四语言表（pet.TR）；拿不到就原样返回。"""
    try:
        m = _live_pet()
        if m is not None:
            return m.TR(s)
        import pet
        return pet.TR(s)
    except Exception:
        return s


def _TS(s):
    """状态行：整句先翻，再把「没下完 / 已有 / 就绪」这类小词逐个换掉。"""
    out = _T(s)
    for w in ("没下完", "已有", "没下", "就绪", "待检测…", "缺", "可用", "不通"):
        try:
            tr = _T(w)
            if tr != w:
                out = out.replace(w, tr)
        except Exception:
            pass
    return out


ITEMS = []


def _fix_engine(log=None):
    """第一项：展开 runtime\\python-embed.zip → engine\\，再给它装 pip。"""
    ok = ensure_engine(log or (lambda s: None))
    _MOD_CACHE.clear()
    return ok


# 声音克隆（F5-TTS）真正跑推理需要的小件。
# 故意不装 f5-tts 自己声明的那一长串：里面的 gradio、datasets、torchcodec、wandb
# 会跟已装好的 cu128 torch 打架（torchcodec 钉死 torch 小版本、gradio 要 numpy>=2
# 而 f5-tts 在 3.10 上钉 numpy<=1.26），一装就是 ResolutionImpossible —— 这就是
# 「EXE 版声音克隆引擎装不上」的真凶。所以改成：小件单独装，本体 --no-deps 装。
F5_DEPS = [
    "numpy<2", "matplotlib", "pydub", "soundfile", "tqdm", "unidecode",
    "pypinyin", "rjieba", "safetensors", "tomli", "cached_path",
    "hydra-core", "omegaconf", "ema_pytorch>=0.5.2", "einops", "einx",
    "torchdiffeq", "transformers", "vocos", "x_transformers>=1.31.14",
    "accelerate", "librosa",
    # f5_tts 的 import 链会无条件拉这两个（实际只有训练分支用得上）：
    # 缺 wandb → model/trainer.py 直接崩；缺 datasets → model/dataset.py 崩。
    # 少了它们，克隆服务能起进程但一调用就 500，就是「EXE 版克隆引擎无法用」。
    "wandb", "datasets",
]


_PROG_FN = None          # 模块级钩子：面板把 sig.prog 挂上来
_RAIN_FN = None          # 模块级钩子：桌宠把「代码墙」挂上来（日志/进度同步进墙）


def _rain(text, prio=False):
    """往绿色代码墙吐一行（prio=True 时优先落地）"""
    fn = _RAIN_FN
    if fn is None or not text:
        return
    try:
        fn(str(text), prio)
    except Exception:
        pass


def _emit_prog(pct, text):
    """进度往上抛；没有面板在听就当没发生"""
    try:
        _rain(text, True)              # 代码墙：进度优先落地
    except Exception:
        pass
    fn = _PROG_FN
    if fn is None:
        return
    try:
        fn(pct, text)
    except Exception:
        pass


_SPIN = "|/-\\"

def _bar(pct, width=18):
    """tqdm 那种小条：██████████░░░░░░░░"""
    try:
        k = int(round(max(0, min(100, float(pct))) * width / 100.0))
    except Exception:
        k = 0
    return "\u2588" * k + "\u2591" * (width - k)


def _parse_prog(s):
    """从一行输出里抠进度：返回 (百分比 或 -1 表示只有条没有数, 简短说明)。

    认不出返回 (None, "")。pip / huggingface_hub / ollama / winget 的进度行
    基本都是一个长相：名字 + 百分比 + |条形| + 明细，这里统一收掉。
    """
    t = (s or "").strip()
    if not t:
        return None, ""
    # ① 标准 tqdm： Fetching 10 files: 80%|████| 8/10 [00:04<00:01, 1.66it/s]
    m = re.search(r"(\d[\d.]*)\s*%\s*\|[^|]*\||(\d+)\s*/\s*(\d+)\s*\|[^|]*\|", t)
    if m:
        pct = -1
        if m.group(1) is not None:
            pct = int(float(m.group(1)))
        elif int(m.group(3) or 0) > 0:
            pct = int(float(m.group(2)) * 100.0 / float(m.group(3)))
        head = re.split(r"\d[\d.]*\s*%", t)[0].strip(" :|")
        tail_m = re.search(r"\|[^|]*\|\s*(.*)$", t)
        tail = (tail_m.group(1) if tail_m else "").strip()
        name = head or "下载中"
        pct = max(0, min(100, pct)) if pct >= 0 else -1
        return pct, ("%s　%s" % (name, tail)).strip()
    # ② ollama pull：pulling 4f6... 45%
    m = re.search(r"(pulling|verifying|writing)\s+\S*\s*(\d{1,3})\s*%", t, re.I)
    if m:
        return int(m.group(2)), "%s %s%%" % (m.group(1), m.group(2))
    # ③ 只要带百分比就算：Downloading ... 45%
    m = re.search(r"(\d{1,3})\s*%", t)
    if m:
        return max(0, min(100, int(m.group(1)))), t[:70]
    # ④ 纯条形图（winget 那种 ██████░░░░）
    solid = re.findall(r"[\u2588\u2593\u2592]", t)
    blank = re.findall(r"[\u2591]", t)
    if len(solid) >= 4 and (len(solid) + len(blank)) > 0:
        return int(len(solid) * 100.0 / (len(solid) + len(blank))), ""
    return None, ""


def _run_stream(cmd, log, timeout=None):
    """跑一条命令，边跑边把关键行丢给日志；返回返回码。

    pip 在管道里默认不吐百分比（rich 只画一行总进度），看起来像卡死。
    所以这里双管齐下：拆 \r 抓进度行 + 盯 %TEMP%\pip-unpack-* 的体积自己算百分比。
    """
    log("\n$ %s" % " ".join(str(x) for x in cmd))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1",
               HF_ENDPOINT="https://hf-mirror.com", PIP_PROGRESS_BAR="on",
               PYTHONUNBUFFERED="1")
    try:
        p = subprocess.Popen([str(x) for x in cmd], cwd=str(BASE), env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace",
                             creationflags=0x08000000)
    except Exception as e:
        log("✘ 起不来：%s" % e)
        return 1
    tail = []
    last_dl = ""
    last_pct = -2
    buf = ""
    tmpdir = tempfile.gettempdir()
    st = {"total": 0, "name": "", "peak": 0, "last": -2, "t": 0.0, "done": False,
          "lb": 0, "sp": 0.0, "ubase": 0,
          "known": set(glob.glob(os.path.join(tmpdir, "pip-unpack-*")))}

    def _sz(txt):
        m2 = re.match(r"([0-9.]+)\s*([kKMG]?)i?B", txt.strip())
        if not m2:
            return 0
        u = m2.group(2).upper()
        return int(float(m2.group(1)) * {"": 1, "K": 1024, "M": 1048576,
                                         "G": 1073741824}.get(u, 1))

    st["last_out"] = time.time()
    # pip 26 是先把大 whl 下到自己的 http 缓存里（%LOCALAPPDATA%\pip\cache\http-v2），
    # 下完才解开到 pip-unpack-*。只盯 unpack 目录的话，2.7 GB 的 torch 从头到尾都是 0%。
    # 所以再记一份缓存体积当底数，拿增长量算百分比。
    st["base"] = None
    st["cache_t"] = 0.0
    st["cache_v"] = 0

    def _cache_bytes():
        now = time.time()
        if now - st["cache_t"] < 1.2:          # 1.2 秒量一次，别把磁盘刷爆
            return st["cache_v"]
        st["cache_t"] = now
        tot = 0
        try:
            for root, _d, files in os.walk(str(PIP_CACHE)):
                for f in files:
                    try:
                        tot += os.path.getsize(os.path.join(root, f))
                    except OSError:
                        pass
        except Exception:
            pass
        st["cache_v"] = tot
        return tot

    def _watch():
        _quiet = 0
        while not st["done"]:
            # 安装器（Inno/winget 那种）不吐文本：静了 12 秒就发一条，别让人以为卡死
            if time.time() - st["last_out"] > 12 and st["peak"] == 0:
                _quiet += 1
                if _quiet % 4 == 1:
                    _emit_prog(-1, "安装器正在解压 / 写盘，别关窗口…")
            else:
                _quiet = 0
            cur = 0
            try:
                # 不排除「已经存在」的目录：pip 是先建 pip-unpack-XXXX 再打
                # "Downloading …"，按快照排除的话那个目录永远被跳过 → 一直 0%。
                # 改成「总量 - 开始下载那一刻的总量」，涨多少算多少。
                for dd in glob.glob(os.path.join(tmpdir, "pip-unpack-*")):
                    for root, _dirs, files in os.walk(dd):
                        for f in files:
                            try:
                                cur += os.path.getsize(os.path.join(root, f))
                            except OSError:
                                pass
            except Exception:
                pass
            cur = max(0, cur - (st["ubase"] or 0))
            # unpack 目录还没动静，就拿 pip 缓存增长当进度（大文件下载主要卡在这一段）
            if st["peak"] == 0 and st["total"] > 0 and st["base"] is not None:
                cur = max(cur, max(0, _cache_bytes() - st["base"]))
            if cur > st["peak"]:
                st["peak"] = cur
            now = time.time()
            gap = now - st["t"]
            if st["peak"] > 102400 and gap > 0.9:
                gain = st["peak"] - st["lb"]
                spd = gain / gap if gap > 0 else 0.0
                st["t"] = now
                st["lb"] = st["peak"]
                st["sp"] = spd
                mb = st["peak"] / 1048576.0
                tot = st["total"]
                sp_txt = ("　%.1f MB/s" % (spd / 1048576.0)) if spd > 0 else ""
                if tot > 0:
                    pct = max(0, min(99, int(st["peak"] * 100.0 / tot)))
                    st["last"] = pct
                    eta = ""
                    if spd > 0:
                        left = int((tot - st["peak"]) / spd)
                        eta = "　剩约 %d 分 %d 秒" % (left // 60, left % 60) if left >= 60 else "　剩约 %d 秒" % left
                    _emit_prog(pct, "正在下载 %s　%d%%（%.1f / %.1f MB）%s%s"
                               % (st["name"] or "", pct, mb, tot / 1048576.0, sp_txt, eta))
                    # 大包 + 慢网：只提醒一次，别让人干等四个小时
                    if (pct >= 1 and tot > 1024 * 1048576 and spd > 0
                            and spd < 600 * 1024 and not st.get("hinted")):
                        st["hinted"] = True
                        log("· 这个包 %.1f GB，按现在 %.0f KB/s 大概要 %.0f 分钟。"
                            "嫌慢可以先取消勾选 torch、用 CPU 版，或换个时间段再装。"
                            % (tot / 1073741824.0, spd / 1024.0, tot / spd / 60.0))
                else:
                    _emit_prog(-1, "正在下载 %s…　已收 %.1f MB%s" % (st["name"] or "", mb, sp_txt))
            time.sleep(0.4)

    threading.Thread(target=_watch, daemon=True).start()

    def handle(raw, cr=False):
        nonlocal last_dl, last_pct
        s = raw.strip()
        if s:
            st["last_out"] = time.time()
        if not s:
            return
        # ⓪ 「Downloading xxx.whl (2753.2 MB)」先认：这行没有百分号，
        # 但被 _parse_prog 当成 0% 吞掉过，结果 total 永远为 0、进度条死活 0%。
        mm = re.search(r"Downloading\s+(\S+?)\s*\(([0-9.]+\s*[kKMG]?i?B)\)", s)
        if mm:
            last_dl = mm.group(1)[:46]
            last_pct = -3
            st["name"] = last_dl
            st["total"] = _sz(mm.group(2))
            st["peak"] = 0
            st["last"] = -2
            st["known"] = set(glob.glob(os.path.join(tmpdir, "pip-unpack-*")))
            st["base"] = _cache_bytes()        # 以此刻的缓存体积为 0 点
            st["cache_t"] = 0.0
            st["cache_v"] = st["base"] or 0
            ub = 0                             # unpack 目录此刻的总量（可能已经建好了）
            try:
                for dd in glob.glob(os.path.join(tmpdir, "pip-unpack-*")):
                    for root, _d, files in os.walk(dd):
                        for f in files:
                            try:
                                ub += os.path.getsize(os.path.join(root, f))
                            except OSError:
                                pass
            except Exception:
                pass
            st["ubase"] = ub
            st["lb"] = 0
            st["t"] = time.time()
            _emit_prog(0, "正在下载 %s（%s）" % (last_dl, mm.group(2)))
            log(s[-200:])
            return
        # ① tqdm 那一类（pip / huggingface / ollama）：只喂实时进度行，不往日志刷屏
        p_pct, p_txt = _parse_prog(s)
        if p_pct is not None:
            if cr:
                if p_pct != last_pct:
                    last_pct = p_pct
                    if p_txt.startswith("下载中") and st["name"]:
                        p_txt = p_txt.replace("下载中", "下载 " + st["name"], 1)
                    _emit_prog(p_pct, p_txt or s[:70])
                return
            if not any(k in s for k in ("ERROR", "Error", "error", "WARNING")):
                if p_pct != last_pct or p_txt:
                    last_pct = p_pct
                    _emit_prog(p_pct, p_txt or s[:70])
                return
        m = re.search(r"(\d{1,3})%\s*\|[^|]*\|\s*([0-9.]+\s*[kKMG]?i?B)\s*/\s*([0-9.]+\s*[kKMG]?i?B)", s)
        if m:
            pct = max(0, min(100, int(m.group(1))))
            if pct != last_pct:
                last_pct = pct
                _emit_prog(pct, "下载中 %d%%（%s / %s）" % (pct, m.group(2), m.group(3)))
            return
        tail.append(s)
        if len(tail) > 40:
            tail.pop(0)
        if ("%" in s or "MB" in s or "GB" in s or "Successfully" in s
                or "ERROR" in s or "error" in s or "Downloading" in s
                or "Installing" in s or "Collecting" in s or "Building" in s):
            log(s[-200:])

    try:
        while True:
            ch = p.stdout.read(1)
            if not ch:
                break
            if ch in "\r\n":
                handle(buf, ch == "\r")
                buf = ""
            else:
                buf += ch
                if len(buf) > 4000:
                    buf = buf[-2000:]
        if buf.strip():
            handle(buf)
        p.wait(timeout=timeout or 60)
    except subprocess.TimeoutExpired:
        log("（这条命令太久没动静，掐掉）")
        try:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    except Exception as e:
        log("✘ 读输出出错：%s" % e)
    finally:
        st["done"] = True
    rc = p.returncode
    if rc not in (0, None):
        log("---- 最后几行（真正的原因就在这）----")
        for ln in tail[-25:]:
            log(ln[-200:])
    return rc


REQ_FILE = BASE / "requirements-engine.txt"     # 照源码版 .venv 导出的全量清单
WHL_CACHE = BASE / "_whl_cache"                 # torch 这类大轮子先在这里落地，重跑不重下
_PIP_LOCK = threading.Lock()                    # 同一套 site-packages 不能被两条 pip 同时写
_PROCS_LOCK = threading.Lock()


def _pip(args, log, timeout=1800):
    """跑一次 pip install，参数拼在后面。"""
    if _door_closed(log, "pip 安装"):
        return 2
    py = python_exe()
    if not py:
        log("✘ 还没有便携 Python，先勾第一项装上它")
        return 1
    return _run_stream([py, "-m", "pip", "install", "--no-warn-script-location",
                        "--timeout", "60", "--retries", "5"] + list(args), log, timeout)


TORCH_VER = "2.11.0"
TORCH_TAG = "cp310-cp310-win_amd64"


def _torch_filename(pkg):
    return "%s-%s+cu128-%s.whl" % (pkg, TORCH_VER, TORCH_TAG)


def _torch_sources(pkg):
    """torch 轮子的几个下载源，按「国内镜像优先」排。

    download.pytorch.org 单连接常常只有 0.2~0.5 MB/s，有时干脆卡住不动（面板表现为「没反应」），
    所以给几个镜像兜底；列表里排前面的先试，探速后再决定从哪个下。
    """
    whl = urllib.parse.quote(_torch_filename(pkg))
    return [
        ("上交镜像", "https://mirror.sjtu.edu.cn/pytorch-wheels/cu128/" + whl),
        ("阿里镜像", "https://mirrors.aliyun.com/pytorch-wheels/cu128/" + whl),
        ("清华镜像", "https://mirrors.tuna.tsinghua.edu.cn/pytorch-wheels/cu128/" + whl),
        ("官方源", "https://download.pytorch.org/whl/cu128/" + whl),
        ("官方 R2", "https://download-r2.pytorch.org/whl/cu128/" + whl),
    ]


def _probe_speed(url, timeout=12, nbytes=2 * 1048576):
    """拉前 2 MB 量一下速度（MB/s），不通就抛异常。"""
    t0 = time.time()
    req = urllib.request.Request(url, headers={"Range": "bytes=0-%d" % (nbytes - 1)})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(nbytes)
    if len(data) < 1024:
        raise IOError("空响应")
    return len(data) / 1048576.0 / max(time.time() - t0, 0.01)


def _rank_sources(pkg, log):
    """给每个源探一次速，快的排前面；全不通返回空表。"""
    alive = []
    for label, url in _torch_sources(pkg):
        try:
            sp = _probe_speed(url)
        except Exception as e:
            log("· %s 连不上（%s），跳过" % (label, type(e).__name__))
            continue
        log("· %s 试速 %.1f MB/s" % (label, sp))
        alive.append((sp, label, url))
    alive.sort(reverse=True)
    return [(l, u) for sp, l, u in alive]


def _dl_whl(url, out, log, threads=16):
    """多线程分段下载（dl_whl.py）：单连接 0.2~0.5 MB/s，16 线程能到 10~15 MB/s。"""
    py = python_exe()
    cands = [BASE / "dl_whl.py", BASE / "_internal" / "dl_whl.py"]
    mp = getattr(sys, "_MEIPASS", "")
    if mp:
        cands.append(Path(mp) / "dl_whl.py")
    dl = next((p for p in cands if p.exists()), None)
    if not (py and dl):
        log("· 没带 dl_whl.py，改用 pip 自带下载（会慢）")
        return False
    log("▶ 多线程下载 %s（%d 线程，断了重跑自动续传）" % (Path(out).name, threads))
    rc = _run_stream([py, str(dl), url, str(out), str(threads)], log, timeout=7200)
    p = Path(out)
    return rc == 0 and p.exists() and p.stat().st_size > 10 * 1024 * 1024


def _fetch_torch(pkg, log):
    """把一个 torch 轮子弄到本地缓存：多源探速 → 16 线程分段下 → 不行换下一个源。"""
    name = _torch_filename(pkg)
    dst = WHL_CACHE / name
    if dst.exists() and dst.stat().st_size > 10 * 1048576:
        log("· %s 本地已有（%.0f MB），跳过下载" % (name, dst.stat().st_size / 1048576.0))
        return True
    order = _rank_sources(pkg, log)
    if not order:
        log("✘ %s：所有下载源都连不上（先看看网络/代理）" % pkg)
        return False
    for label, url in order:
        log("· 从 %s 下 %s" % (label, name))
        if _dl_whl(url, dst, log):
            return True
        log("· %s 这次没下完，换下一个源接着来" % label)
    return False


def _fix_torch(log=None):
    """torch + torchaudio，CUDA 12.8 版。

    顺序：先看装没装（装过 CUDA 版就直接跳过，不重下 2.7 GB）→ 探速挑最快的源
    → 16 线程分段把轮子拽到本地 → pip 离线装本地文件 → 实在不行才回落到 pip 直连。
    """
    log = log or (lambda s: None)
    py = python_exe()
    if py:
        got, _e = _run_py_json(
            py, "import json\n"
                "try:\n"
                "    import torch\n"
                "    print('RESULT'+json.dumps({'v':torch.__version__,'c':bool(torch.cuda.is_available())}))\n"
                "except Exception:\n"
                "    print('RESULT'+json.dumps({'v':'','c':False}))\n")
        if got and got.get("c"):
            log("· torch 已经是 CUDA 版（%s），这一步跳过" % got.get("v"))
            return True

    try:
        WHL_CACHE.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    allok = all([_fetch_torch(p, log) for p in ("torch", "torchaudio")])
    if allok:
        log("▶ 本地装 torch + torchaudio（CUDA 12.8）")
        rc = _pip(["--no-index", "--find-links", str(WHL_CACHE), "--no-deps",
                   "torch==%s+cu128" % TORCH_VER, "torchaudio==%s+cu128" % TORCH_VER], log, timeout=3600)
        if rc == 0:
            log("✔ torch / torchaudio 装好了（本地文件，没再走网络）")
            return True
        log("⚠ 本地文件装不上，改用官方源直连")
    log("▶ 走 pip 直连官方源（单连接，慢，别关窗口）")
    rc = _pip(["--no-deps", "torch==%s+cu128" % TORCH_VER, "torchaudio==%s+cu128" % TORCH_VER,
               "--index-url", CUDA_INDEX], log, timeout=7200)
    if rc != 0:
        log("⚠ CUDA 版没装上，退回 CPU 版（能用，但慢）")
        rc = _pip(["--no-deps", "torch", "torchaudio",
                   "--index-url", "https://download.pytorch.org/whl/cpu"], log, timeout=7200)
    return rc == 0


def _fix_all(log=None):
    """照源码版把整套依赖联网装齐（requirements-engine.txt），torch 留到最后。"""
    log = log or (lambda s: None)
    if not python_exe():
        ensure_engine(log)
    if not python_exe():
        log("✘ 便携 Python 没准备好，先装第一项")
        return False
    if REQ_FILE.exists():
        log("▶ 装全部依赖（照源码版清单，179 个包，慢慢等；torch 最后单独装）")
        rc = _pip(["-r", str(REQ_FILE), "-i", PIP_MIRROR], log, timeout=5400)
        if rc != 0:
            log("⚠ 整单没全成（个别包网络失败很常见），再补一遍常用件")
            rc2 = _pip(F5_DEPS + ["edge-tts", "soundcard", "faster-whisper",
                                  "transformers", "PySide6"], log, timeout=3600)
            rc = rc2 if rc2 == 0 else rc
    else:
        log("· 没找到 requirements-engine.txt，改成装常用件")
        rc = _pip(F5_DEPS + ["edge-tts", "soundcard", "faster-whisper",
                             "transformers", "PySide6"], log, timeout=3600)
    _MOD_CACHE.clear()
    # torch / torchaudio 放最后：小件先落地，立刻就能用；2.7 GB 的巨无霸最后慢慢下
    ok_t = _fix_torch(log)
    if rc != 0:
        log("✘ 有包没装上，往上看报错；也可以去跑「一键安装依赖.bat」")
        return False
    log("✔ 依赖装完了（和源码版同一套）")
    return ok_t or True


def _fix_f5(log=None):
    """声音克隆：先按源码版把依赖装齐，再用 --no-deps 装 f5-tts 本体。

    f5-tts 自己声明的一串依赖里有 torchcodec（钉死 torch 小版本）这类东西，
    直接 pip install f5-tts 会解析失败（ResolutionImpossible）——所以本体单独装。
    """
    log = log or (lambda s: None)
    _fix_all(log)
    log("▶ 装 f5-tts 本体（--no-deps，不动 torch）")
    rc = _pip(["--no-deps", "f5-tts", "-i", PIP_MIRROR], log, timeout=1800)
    if rc != 0:
        log("✘ f5-tts 本体没装上")
        return False
    py = python_exe()
    got, err = _run_py_json(
        py, "import json\n"
            "try:\n"
            "    from f5_tts.api import F5TTS\n"
            "    print('RESULT'+json.dumps({'ok':1}))\n"
            "except Exception as e:\n"
            "    print('RESULT'+json.dumps({'ok':0,'e':str(e)[:120]}))\n",
        timeout=600)
    _MOD_CACHE.clear()
    if not (got or {}).get("ok"):
        log("✘ 装上了但加载失败：%s" % ((got or {}).get("e") or err or "看上面的红字"))
        return False
    log("✔ 声音克隆引擎就绪（和源码版一样）")
    return True


def _build_items():
    ITEMS.clear()
    ITEMS.append(("环境  ·  运行库", "① 便携 Python + pip（第一个装它）", _chk_engine_env,
                  _fix_engine, "没它什么都装不了；点安装会自动从 runtime 展开，不用你动手"))
    ITEMS.append(("环境  ·  运行库", "语音读写（torchaudio / soundfile）", _chk_audio,
                  ["{PY}", "-m", "pip", "install", "soundfile", "-i", PIP_MIRROR], "克隆和播放要用"))
    ITEMS.append(("环境  ·  运行库", "② 全部依赖（照源码版一次装齐）", _chk_all,
                  _fix_all,
                  "179 个包，联网装；装完语音、克隆、本地模型全能跑"))
    ITEMS.append(("环境  ·  运行库", "F5-TTS 克隆运行库", _chk_f5,
                  _fix_f5,
                  "声音克隆；会先照源码版装齐依赖，再装本体（不动 torch）"))
    ITEMS.append(("环境  ·  运行库", "Faster-Whisper 语音识别", _chk_whisper,
                  ["{PY}", "-m", "pip", "install", "faster-whisper", "-i", PIP_MIRROR], "听你说话"))
    ITEMS.append(("环境  ·  运行库", "transformers", _chk_tf,
                  ["{PY}", "-m", "pip", "install", "transformers", "-i", PIP_MIRROR], "本地模型加载"))
    ITEMS.append(("环境  ·  运行库", "PySide6", _chk_qt,
                  ["{PY}", "-m", "pip", "install", "PySide6", "-i", PIP_MIRROR], "界面"))
    ITEMS.append(("环境  ·  运行库", "Pillow（PIL，拖图进来要用）", _chk_pil,
                  ["{PY}", "-m", "pip", "install", "pillow", "-i", PIP_MIRROR],
                  "拖图进来做去背 / 缩放收尾 / 键帽贴图；exe 里已自带"))
    ITEMS.append(("环境  ·  运行库", "ffmpeg", _chk_ffmpeg,
                  ["winget", "install", "--id", "Gyan.FFmpeg", "-e", "--silent",
                   "--accept-package-agreements", "--accept-source-agreements"],
                  "音视频转码；用 winget 装，装完要重开程序才认 PATH"))
    ITEMS.append(("环境  ·  运行库", "torch（CUDA 版，排在最后装）", _chk_torch,
                  _fix_torch,
                  "显卡算力；16 线程分段下载，装过 CUDA 版就跳过不重下"))

    ITEMS.append(("环境  ·  运行库", "ollama（本地大模型运行时）", _chk_ollama, _fix_ollama,
                  "7B/14B/32B 本地模型都靠它跑；点安装会静默装好并把服务拉起来"))
    ITEMS.append(("模型  ·  权重", "F5-TTS 克隆权重", _chk_f5w,
                  ["{PY}", "-c",
                   "import os;os.environ.setdefault('HF_ENDPOINT','https://hf-mirror.com');"
                   "from huggingface_hub import snapshot_download as s;"
                   "s('SWivid/F5-TTS', allow_patterns=['F5TTS_v1_Base/*','*.txt','*.json','*.yaml'])",
                   ],
                  "声音克隆必装（约 1.3GB，只下 v1_Base）"))
    ITEMS.append(("模型  ·  权重", "whisper 语音识别权重", _chk_whisperw,
                  ["{PY}", str(BASE / "download_model.py"), "whisper"],
                  "按住说话必装（约 460MB）"))
    ITEMS.append(("模型  ·  权重", "Qwen2.5-1.5B（本地大脑）",
                  lambda: _chk_model("Qwen2.5-1.5B-Instruct", "Qwen2.5-1.5B", 1.0),
                  ["{PY}", str(BASE / "download_model.py"), "qwen"], "★ 显存 ≤8G 首选：最快最稳（约 3GB）"))
    ITEMS.append(("模型  ·  权重", "DeepSeek-R1-1.5B",
                  lambda: _chk_model("DeepSeek-R1-Distill-Qwen-1.5B", "DeepSeek-1.5B", 1.0),
                  ["{PY}", str(BASE / "download_model.py"), "1.5b"], "备选：答得更绕（约 3GB）"))
    ITEMS.append(("模型  ·  权重", "Qwen2.5-3B-Instruct",
                  lambda: _chk_model("Qwen2.5-3B-Instruct", "Qwen2.5-3B", 5.0),
                  ["{PY}", str(BASE / "download_model.py"), "3b"], "8G 想更聪明就它（约 7GB）"))
    # ---- ollama 大模型：按显卡挑（自动 Q4 量化，选一个就够）----
    for _tag, _label, _gb, _note in (
            ("qwen2.5:1.5b", "Qwen2.5-1.5B（ollama·保底）", 1.0,
             "★ 保底就用它：1GB 左右，8G 卡秒装秒答，显卡吃得干干净净"),
            ("qwen2.5:3b", "Qwen2.5-3B（ollama）", 2.0,
             "★ 5060 8G 推荐：小、快、稳（约 2GB）"),
            ("qwen2.5:7b", "Qwen2.5-7B（ollama）", 5.0,
             "★ 5060 / 5070 推荐（约 5GB）"),
            ("deepseek-r1:7b", "DeepSeek-R1-7B（ollama）", 5.0,
             "5060 / 5070 想让它先思考（约 5GB）"),
            ("qwen2.5:14b", "Qwen2.5-14B（ollama）", 9.0,
             "★ 5070Ti / 5080 推荐（16G 显存，约 9GB）"),
            ("deepseek-r1:14b", "DeepSeek-R1-14B（ollama）", 9.0,
             "5070Ti / 5080 先思考版（约 9GB）"),
            ("qwen2.5:32b", "Qwen2.5-32B（ollama）", 20.0,
             "★ 5090 推荐：32G 整块吃下（约 20GB）"),
            ("deepseek-r1:32b", "DeepSeek-R1-32B（ollama）", 20.0,
             "5090 长推理版（约 20GB）")):
        _nm = _label
        OLLAMA_TAGS[_nm] = _tag
        OLLAMA_SIZE[_tag] = _gb
        ITEMS.append(("模型  ·  权重", _nm,
                      (lambda t=_tag, l=_label, g=_gb: _chk_ol(t, l, g)),
                      _fix_ol(_tag, _gb), _note))

    # ---- 「不推荐」那几项（HF 14B 全量 / DeepSeek-7B）主人要求撤掉，别摆出来 ----


_build_items()

# 默认勾选的模型权重（只有这三样）：声音克隆权重、语音识别权重、1.5B 本地大脑。
# 其余大模型一律不预先勾，想装自己点。
DEFAULT_CHECK = {
    "F5-TTS 克隆权重",
    "whisper 语音识别权重",
    "Qwen2.5-1.5B（本地大脑）",
}

G0, G1 = "#7fb2ff", "#ff9ec4"


class _Sig(QObject):
    row = Signal(int, str, bool)      # 行号, 状态文本, 是否就绪
    log = Signal(str)
    done = Signal(str)
    prog = Signal(int, str)          # 下载百分比(-1=不确定), 文案
    probe = Signal(dict)             # 联通性结果：{"pypi": True, "hf": False, ...}
    speed = Signal(float)            # 实测网速 KB/s（-1=测不出/已跳过）


# 装东西要用到的几个外网站点。检测前先各开一根线去敲一下 443，
# 敲通了才说明"这个源在外网上够得着"，敲不通就别白等下载。
PROBE = {
    "pypi":   ("pypi.tuna.tsinghua.edu.cn", 443, "PyPI 清华源"),
    "torch":  ("download.pytorch.org", 443, "torch 官方源"),
    "hf":     ("hf-mirror.com", 443, "HF 镜像（模型权重）"),
    "ollama": ("ollama.com", 443, "Ollama 官网"),
}
# 每行归到哪个源（空字符串＝本地件，不用联网）
_PROBE_OF = {}


def _probe_key(i):
    """按条目判它要从哪个源下东西"""
    try:
        grp, name = ITEMS[i][0], ITEMS[i][1]
    except Exception:
        return ""
    if "模型" in grp:
        return "hf"                    # 权重全走 HF 镜像
    if "torch" in name.lower():
        return "torch"
    if "ollama" in name.lower():
        return "ollama"
    if name.startswith("PySide6") or "ffmpeg" in name.lower():
        return ""                      # 自带 / 系统件
    return "pypi"


def _tcp_ok(host, port=443, timeout=3.0):
    """最轻的联通性检查：只握手，不发请求，3 秒够不着就算不通"""
    try:
        s = socket.create_connection((host, port), timeout)
        try:
            s.settimeout(0.2)
        except Exception:
            pass
        s.close()
        return True
    except Exception:
        return False


def _measure_speed(limit_sec=1.6, cap_kb=600):
    """粗测外网速度：从 PyPI 清华源拉一小段页面，按实际字节/耗时算 KB/s。
    只读 1.6 秒、最多 600 KB，不会拖慢面板，也不会把流量跑满。"""
    url = PIP_MIRROR.rstrip("/") + "/pip/"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 MOCOAI"})
        t0 = time.time()
        got = 0
        with urllib.request.urlopen(req, timeout=5) as r:
            while time.time() - t0 < limit_sec:
                b = r.read(32768)
                if not b:
                    break
                got += len(b)
                if got >= cap_kb * 1024:
                    break
        el = max(0.25, time.time() - t0)
        return got / 1024.0 / el            # KB/s
    except Exception:
        return -1.0


def _fmt_speed(kb):
    if kb is None or kb < 0:
        return _T("速度 —")
    if kb >= 1024:
        return "↓ %.1f MB/s" % (kb / 1024.0)
    return "↓ %d KB/s" % int(kb)


_LAMPS = {}


def _lamp(color):
    """条目名前面那颗小灯：一个带光晕的圆点，绿=能装，灰=源不通"""
    ic = _LAMPS.get(color)
    if ic is not None:
        return ic
    pm = QPixmap(14, 14)
    pm.fill(Qt.transparent)
    pt = QPainter(pm)
    try:
        pt.setRenderHint(QPainter.Antialiasing, True)
        pt.setPen(Qt.NoPen)
        glow = QColor(color)
        glow.setAlpha(70)
        pt.setBrush(glow)
        pt.drawEllipse(1, 1, 12, 12)
        pt.setBrush(QColor(color))
        pt.drawEllipse(4, 4, 6, 6)
    finally:
        pt.end()
    ic = QIcon(pm)
    _LAMPS[color] = ic
    return ic


class EnvDialog(QDialog):
    def __init__(self, parent=None, auto=True):
        super().__init__(parent)
        # 默认的 Qt.Dialog 在 Windows 上只有一个 ✕，这里要回最小化和最大化
        self.setWindowFlags(Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
                            | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
                            | Qt.WindowCloseButtonHint)
        self.setWindowTitle(_T("环境与模型检测  v1.0"))
        self.resize(860, 620)
        self.setStyleSheet(DARK)
        self._proc = None
        self._procs = set()          # 并行装时同时有好几条命令在跑，停的时候要全掐
        self._stop_flag = False
        self.sig = _Sig()
        self.sig.row.connect(self._set_row)
        self.sig.log.connect(self._log)
        self.sig.done.connect(self._on_done)
        self.sig.prog.connect(self._on_prog)
        self.sig.probe.connect(self._on_probe)
        self.sig.speed.connect(self._on_speed)
        # 条目名前面那颗小灯（联通性通过亮绿）
        self._online = {}
        self._busy = False
        self._beat_sec = 0
        self._beat_text = ""
        self._live_pct = None      # 最近一次拿到的百分比（-1=只知道在动）
        self._live_text = ""       # 不定模式的说明
        self._live_line = ""       # 定好百分比后那一行的正文
        self._live_st = None       # 这一段下载的起点，用来算速度和剩余
        self._live_st_pct = 0
        self._beat_t = QTimer(self)
        self._beat_t.setInterval(1000)
        self._beat_t.timeout.connect(self._beat_tick)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 12)
        lay.setSpacing(10)

        bar = QHBoxLayout()
        self._hint_fmt = ("缺的已经自动勾好，点「安装勾选」补齐；想一次装全就点「一键安装」", ())
        self.lb = QLabel(_T(self._hint_fmt[0]))
        bar.addWidget(self.lb, 1)
        self.b_check = QPushButton(_T("检测"))
        self.b_stop = QPushButton(_T("停止"))
        self.b_one = QPushButton(_T("一键安装"))
        self.b_one.setObjectName("go2")
        self.b_one.setMinimumWidth(96)
        self.b_go = QPushButton(_T("安装勾选"))
        self.b_go.setObjectName("go")
        self.b_go.setMinimumWidth(110)
        self.b_del = QPushButton(_T("删模型"))
        self.b_del.setObjectName("del")
        self.b_del.setToolTip("删掉勾选的模型权重，腾磁盘；以后能重新下")
        self.b_bat = QPushButton(_T("一键BAT"))
        self.b_bat.setObjectName("go2")
        self.b_bat.setToolTip("面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」")
        self.b_bat.setMinimumWidth(90)
        for b in (self.b_check, self.b_stop, self.b_one, self.b_bat, self.b_del, self.b_go):
            bar.addWidget(b)

        # 检测旁边的小表：联网速度 + 最低延迟
        self._speed_fmt = (None, None, None)
        self.lb_speed = QLabel(_fmt_speed(None))
        self.lb_speed.setMinimumWidth(126)
        self.lb_speed.setStyleSheet("color:#8fa3bd;font-size:12px;")
        self.lb_speed.setToolTip("点「检测」时顺手测：各下载源通不通、通得有多快（拿 PyPI 源下 ~0.5 MB 估算）")
        bar.insertWidget(2, self.lb_speed)

        # 依赖/模型专用的联网小门（独立于主程序那颗灯，默认开）
        self.b_net = QPushButton("")
        self.b_net.setObjectName("go2")
        self.b_net.setMinimumWidth(118)
        self.b_net.setToolTip("只给「装依赖 / 下模型」用的联网开关，默认开。\n"
                              "它独立于主程序那颗「联网」灯：主程序断网也能在这儿装；\n"
                              "这个关掉，面板就一律不下载（其它功能照旧按主程序那颗灯走）。")
        self.b_net.clicked.connect(self.toggle_net_door)
        bar.addWidget(self.b_net)
        lay.addLayout(bar)

        self.plive = QLabel("")
        self.plive.setFixedHeight(24)
        self.plive.setStyleSheet(
            "QLabel{background:#1b1e26;color:#8fd6a8;border:1px solid #2e3340;"
            "border-radius:6px;padding:0 8px;font-family:Consolas,'Cascadia Mono',monospace;"
            "font-size:12px;}")
        self.plive.hide()
        lay.addWidget(self.plive)

        self.prg = QProgressBar()
        self.prg.setRange(0, 100)
        self.prg.setValue(0)
        self.prg.setFixedHeight(10)
        self.prg.setTextVisible(False)
        self.prg.setStyleSheet(
            "QProgressBar{background:#1b1e26;border:1px solid #2e3340;border-radius:5px;}"
            "QProgressBar::chunk{border-radius:5px;background:qlineargradient("
            "x1:0,y1:0,x2:1,y2:0,stop:0 #22e072,stop:1 #9af3b6);}")
        self.prg.hide()
        lay.addWidget(self.prg)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels([_T("勾选"), _T("条目"), _T("状态"), _T("说明")])
        self.tree.setColumnWidth(0, 64)
        self.tree.setColumnWidth(1, 244)
        self.tree.setColumnWidth(2, 280)
        self.tree.setIndentation(16)
        self.tree.header().setStretchLastSection(True)
        lay.addWidget(self.tree, 3)

        self.logv = QTextEdit()
        self.logv.setReadOnly(True)
        self.logv.setPlaceholderText("安装/检测日志会在这里滚动…")
        lay.addWidget(self.logv, 2)

        self.b_check.clicked.connect(self.check_all)
        self.b_stop.clicked.connect(self.stop_all)
        self.b_one.clicked.connect(self.one_click)
        self.b_bat.clicked.connect(self.run_bat)
        self.b_del.clicked.connect(self.delete_models)
        self.b_go.clicked.connect(self.install_checked)
        if FROZEN:
            self.b_one.setText(_T("一键装运行库"))
            self._hint("面板装不上就点「一键BAT」，跑安装目录里的 一键安装依赖.bat")

        self._rows = []
        try:
            _OPEN.append(self)
        except Exception:
            pass
        self._build_tree()
        # 小门状态从配置里恢复（默认开）
        try:
            p = self.parent()
            cfg0 = getattr(p, "cfg", None)
            if isinstance(cfg0, dict):
                NET_DOOR["on"] = bool(cfg0.get("env_net", True))
        except Exception:
            NET_DOOR["on"] = True
        self._sync_net_btn()
        BUSY["on"] = False
        py0 = python_exe()
        if py0:
            self._log(_T("下载环境：%s") % py0)
        elif FROZEN:
            self._log(_T("下载环境：还没展开（点「安装勾选」会自动从 runtime 展开便携 Python）"))
        if auto:
            self.check_all()
        else:
            # 首次启动自动弹出来时先不动手：全量检测要逐个起子进程（十几项、半分钟），
            # 一开就扫会让人觉得"卡住了"。点「检测」再跑。
            self._hint("点「检测」看看现在缺什么；缺的勾上再点「安装勾选」")

    # ---- 翻译 / 切语言重翻 ----
    def _hint_text(self):
        s, args = getattr(self, "_hint_fmt", ("", ()))
        out = _T(s)
        if args:
            tr = tuple((_T(a) if isinstance(a, str) else a) for a in args)
            try:
                out = out % tr
            except Exception:
                try:
                    out = s % args
                except Exception:
                    out = s
        return _TS(out)

    def _hint(self, s, *args):
        """提示条：记下中文原文和参数，切语言时能重翻一遍"""
        try:
            self._hint_fmt = (s, args)
            self.lb.setText(self._hint_text())
        except Exception:
            pass

    def retranslate(self):
        """语言切换后，把整个面板的静态文字重刷一遍（状态列、勾选、日志保持不动）"""
        try:
            self.setWindowTitle(_T("环境与模型检测  v1.0"))
        except Exception:
            pass
        try:
            self.b_check.setText(_T("检测"))
            self.b_stop.setText(_T("停止"))
            self.b_one.setText(_T("一键装运行库") if FROZEN else _T("一键安装"))
            self.b_go.setText(_T("安装勾选"))
            self.b_del.setText(_T("删模型"))
            self.b_bat.setText(_T("一键BAT"))
            self.b_del.setToolTip(_T("删掉勾选的模型权重，腾磁盘；以后能重新下"))
            self.b_bat.setToolTip(_T("面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」"))
            self.lb_speed.setToolTip(_T("点「检测」时顺手测：各下载源通不通、通得有多快（拿 PyPI 源下 ~0.5 MB 估算）"))
            self.b_net.setToolTip(_T("只给「装依赖 / 下模型」用的联网开关，默认开。\n"
                                     "它独立于主程序那颗「联网」灯：主程序断网也能在这儿装；\n"
                                     "这个关掉，面板就一律不下载（其它功能照旧按主程序那颗灯走）。"))
            self.logv.setPlaceholderText(_T("安装/检测日志会在这里滚动…"))
            self.tree.setHeaderLabels([_T("勾选"), _T("条目"), _T("状态"), _T("说明")])
            self.lb.setText(self._hint_text())
        except Exception:
            pass
        try:
            gs = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
            for g in gs:
                grp = g.data(0, Qt.UserRole)
                if grp:
                    g.setText(0, _T(grp) + (_T("　（★ 是按显存挑的推荐项）") if "模型" in str(grp) else ""))
                for k in range(g.childCount()):
                    c = g.child(k)
                    nm = c.data(0, Qt.UserRole + 1)
                    nt = c.data(0, Qt.UserRole + 2)
                    if nm:
                        c.setText(1, _T(str(nm)))
                        c.setToolTip(1, _T(str(nm)))
                    if nt:
                        c.setText(3, _T(str(nt)))
                        c.setToolTip(3, _T(str(nt)))
        except Exception:
            pass
        try:
            self._sync_net_btn()
        except Exception:
            pass
        try:
            st = getattr(self, "_speed_fmt", None)
            if st:
                self._paint_speed(*st)
        except Exception:
            pass

    # ---- 表格 ----
    def _build_tree(self):
        self.tree.clear()
        self._rows = []
        groups = {}
        for gi, (grp, name, fn, fix, note) in enumerate(ITEMS):
            g = groups.get(grp)
            if g is None:
                _title = _T(grp) + (_T("　（★ 是按显存挑的推荐项）") if "模型" in grp else "")
                g = QTreeWidgetItem(self.tree, [_T(_title), "", "", ""])
                f = g.font(0)
                f.setBold(True)
                g.setFont(0, f)
                g.setForeground(0, QColor(G0 if "环境" in grp else G1))
                g.setExpanded(True)
                g.setFirstColumnSpanned(True)
                groups[grp] = g
                g.setData(0, Qt.UserRole, grp)
            it = QTreeWidgetItem(g, ["", _T(name), _T("待检测…"), _T(note)])
            if fn is None:                     # 分隔行：一条灰线，不勾不测
                it.setFirstColumnSpanned(True)
                it.setFlags(Qt.NoItemFlags)
                it.setText(0, _T(name))
                it.setText(1, "")
                it.setText(2, "")
                it.setText(3, "")
                it.setForeground(0, QColor("#7b8398"))
                _f2 = it.font(0)
                _f2.setItalic(True)
                it.setFont(0, _f2)
                self._rows.append(it)
                continue
            it.setToolTip(1, _T(name))
            it.setToolTip(3, _T(note))
            it.setData(0, Qt.UserRole + 1, name)
            it.setData(0, Qt.UserRole + 2, note)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Unchecked if fix else Qt.Unchecked)
            it.setData(0, Qt.UserRole, gi)
            if not fix:
                it.setForeground(2, QColor("#8b90a0"))
            self._rows.append(it)

    def _set_row(self, idx, text, ok):
        try:
            if ITEMS[idx][2] is None:          # 分隔行
                return
            it = self._rows[idx]
            self._st_raw = getattr(self, "_st_raw", {})
            self._st_raw[idx] = text
            it.setText(2, _TS(text))
            it.setForeground(2, QColor("#63d68b" if ok else "#ff8f8f"))
            # 缺的运行库默认勾上（模型动辄几个 G，不替主人拿主意）
            fix = ITEMS[idx][3]
            grp = ITEMS[idx][0]
            nm = ITEMS[idx][1] if len(ITEMS[idx]) > 1 else ""
            if fix:
                if "模型" in grp:
                    # 模型权重只默认勾这三样：克隆权重、识别权重、1.5B 本地大脑。
                    # 3B/7B/14B/32B 那堆显存不够就白下几个 G，绝不替主人拿主意
                    on = (nm in DEFAULT_CHECK) and not ok
                else:
                    on = not ok
                it.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        except Exception:
            pass

    def _on_prog(self, pct, text):
        """所有下载/安装都走这里：一行 tqdm 那样实时刷新，看着就在跑"""
        try:
            now = time.time()
            self.prg.show()
            self.plive.show()
            text = (str(text or "")).strip()
            if pct is None or pct < 0:
                self.prg.setRange(0, 0)          # 不确定模式，条自己来回跑
                self._live_pct = -1
                self._live_text = text or "正在下载"
                self._live_line = ""
            else:
                pct = max(0, min(100, int(pct)))
                self.prg.setRange(0, 100)
                self.prg.setValue(pct)
                self._live_pct = pct
                self._live_text = text or "下载中"
                if self._live_st is None:
                    self._live_st = now
                    self._live_st_pct = pct
                el = now - self._live_st
                done = pct - self._live_st_pct
                spd = (done / el) if (el > 2.0 and done > 0) else None
                if spd and spd > 0:
                    eta = int((100 - pct) / spd)
                    extra = "　%.1f%%/s　剩约 %s" % (
                        spd, ("%d 分 %d 秒" % (eta // 60, eta % 60)) if eta >= 60 else ("%d 秒" % eta))
                else:
                    extra = ""
                name = text if len(text) <= 56 else text[:54] + "…"
                self._live_line = "%s　│%s│ %3d%%%s" % (name, _bar(pct), pct, extra)
            self._beat_sec = 0
            self._live_refresh()
        except Exception:
            pass

    def _live_refresh(self):
        """把实时行画出来（每秒补一次秒数，让数字一直在走）"""
        try:
            if not self.plive.isVisible():
                return
            if self._live_pct is None or self._live_pct < 0:
                sp = _SPIN[self._beat_sec % 4]
                self.plive.setText("%s  %s　│%s│　已 %d 秒（网慢会久一点，别点停）"
                                   % (sp, (self._live_text or "正在下载")[:52],
                                      "░" * 18, self._beat_sec))
            else:
                self.plive.setText("%s　·　已 %d 秒" % (self._live_line, self._beat_sec))
        except Exception:
            pass

    def _beat_tick(self):
        """没输出也要动：每秒把已经等了多久写出来，别让人以为卡死"""
        if not self._busy:
            return
        self._beat_sec += 1
        self._live_refresh()
        if self.plive.isVisible():
            self._hint("正在装，别关窗口…")

    def _log(self, s):
        try:
            _rain(s)                   # 代码墙：普通日志低一档
            self.logv.append(s.rstrip())
            sb = self.logv.verticalScrollBar()
            sb.setValue(sb.maximum())
        except Exception:
            pass

    # ---- 检测 ----
    def check_all(self):
        """点「检测」：先多线程敲一遍各下载源，通了把条目点亮，再逐条查缺什么"""
        self._hint("先测联通性…（PyPI / torch / 模型镜像 / Ollama 同时敲）")
        self.b_check.setEnabled(False)
        self._online = {}

        def probe_work():
            keys = [k for k in PROBE]
            res, lat = {}, {}
            lock = threading.Lock()

            def one(k):
                host, port, _ = PROBE[k]
                t0 = time.time()
                v = _tcp_ok(host, port)
                with lock:
                    res[k] = v
                    lat[k] = int((time.time() - t0) * 1000) if v else -1

            ths = [threading.Thread(target=one, args=(k,), daemon=True) for k in keys]
            for t in ths:
                t.start()
            for t in ths:
                t.join(timeout=6.0)        # 单个源最多等 6 秒，不拖住整轮
            spd = None
            with lock:
                snap = dict(res)
                snap["__lat__"] = dict(lat)
            if not NET_DOOR.get("on"):
                spd = -1.0                 # 小门关着：不测速，不替你跑流量
                snap["__nodoor__"] = True
            elif any(snap.get(k) for k in keys):
                spd = _measure_speed()     # 一个源都不通就不用测速了
                self.sig.speed.emit(spd if spd is not None else -1.0)
            snap["__speed__"] = spd if spd is not None else -1.0
            self.sig.probe.emit(snap)

        threading.Thread(target=probe_work, daemon=True).start()

    def _on_speed(self, kb):
        """测速先回来就先亮出来，不用等联通性那轮收尾"""
        try:
            self._paint_speed(kb, None, None)
        except Exception:
            pass

    def _paint_speed(self, kb, best_ms=None, note=None):
        self._speed_fmt = (kb, best_ms, note)
        txt = _fmt_speed(kb)
        if best_ms:
            txt += " · %dms" % best_ms
        if note:
            txt += _T(note)
        try:
            self.lb_speed.setText(txt)
            if kb is None or kb < 0:
                col = "#8b90a0"
            elif kb >= 1024:
                col = "#63d68b"
            elif kb >= 150:
                col = "#ffd479"
            else:
                col = "#ff8f8f"
            self.lb_speed.setStyleSheet("color:%s;font-size:12px;" % col)
        except Exception:
            pass

    def _on_probe(self, res):
        """联通性结果回来了：给每行记上「源可达」，通了的行点上彩色并扫一道光"""
        try:
            self._online = {k: bool((res or {}).get(k)) for k in PROBE}
            bits = []
            for k, (host, port, label) in PROBE.items():
                ok = bool(self._online.get(k))
                bits.append("%s %s" % (label.split("（")[0], "✓" if ok else "✗"))
                self._log("联通性 %-16s %s  (%s:%d)"
                          % (label, _T("可达") if ok else _T("不可达"), host, port))
            okn = sum(1 for v in self._online.values() if v)
            self._probe_note = _T("%d/%d 个源可达") % (okn, len(PROBE))
            lat = res.get("__lat__") or {}
            spd = res.get("__speed__")
            best = min([v for v in lat.values() if isinstance(v, int) and v > 0], default=None)
            self._paint_speed(spd, best, "（小门关）" if res.get("__nodoor__") else None)
            if lat:
                self._log(_T("延迟：") + "　".join("%s %s"
                                          % (PROBE[k][2].split("（")[0],
                                             ("%dms" % lat[k]) if lat.get(k, -1) > 0 else _T("不通"))
                                          for k in PROBE))
            self._hint("联通性：%s　（%s）", "　".join(bits), self._probe_note)
            # 逐行点灯：源可达的那行，名字前面亮一颗绿灯；本地件不点；源不通点灰灯
            for i, it in enumerate(self._rows):
                if ITEMS[i][2] is None:        # 分隔行
                    continue
                key = _probe_key(i)
                if not key:
                    it.setIcon(1, QIcon())
                    it.setData(1, Qt.UserRole, None)
                    continue
                ok = bool(self._online.get(key))
                it.setIcon(1, _lamp("#3ddc7f" if ok else "#5a6172"))
                it.setData(1, Qt.UserRole, ok)
                it.setToolTip(1, "%s\n下载源：%s（%s）"
                              % (ITEMS[i][1], PROBE[key][2], _T("可达") if ok else _T("不可达")))
        except Exception:
            self._log("联通性点灯失败：" + str(sys.exc_info()[1])[:60])
        finally:
            self._start_checks()

    def _start_checks(self):
        """真正的逐条体检（起子进程那套），跑完发 done"""
        note = getattr(self, "_probe_note", "")
        self._hint("%s%s", "正在检测…", ("　" + note if note else ""))

        def work():
            for i, (grp, name, fn, fix, note) in enumerate(ITEMS):
                if fn is None:                 # 分隔行，不检测
                    continue
                try:
                    ok, text = fn()
                except Exception as e:
                    ok, text = False, "检测出错：%s" % str(e)[:40]
                self.sig.row.emit(i, text, bool(ok))
            self.sig.done.emit("检测完了")

        threading.Thread(target=work, daemon=True).start()

    def _on_done(self, msg):
        self._busy = False
        try:
            self._beat_t.stop()
            self.prg.hide()
            self.plive.hide()
            self._live_st = None
            self._live_pct = None
        except Exception:
            pass
        note = getattr(self, "_probe_note", "")
        self._hint("%s%s", msg, ("　" + note if note else ""))
        self.b_check.setEnabled(True)
        try:
            self.tree.scrollToTop()
        except Exception:
            pass
        fails = getattr(self, "_last_fails", None)
        if fails:
            self._last_fails = None
            self._offer_bat(fails)

    # ---- 装不上时，指路到一键 BAT ----
    def _bat_file(self):
        """安装版找 一键安装依赖.bat，源码版退回原来的 一键安装.bat。"""
        for n in ("一键安装依赖.bat", "一键安装.bat"):
            p = BASE / n
            if p.exists():
                return p
        return BASE / "一键安装依赖.bat"

    def _offer_bat(self, names):
        from PySide6.QtWidgets import QMessageBox
        bat = self._bat_file()
        box = QMessageBox(self)
        box.setWindowTitle(_T("这几项没装上"))
        box.setIcon(QMessageBox.Warning)
        box.setText(_T("面板里有 %d 项没装成功：\n\n· %s") % (len(names), "\n· ".join(names[:6])))
        box.setInformativeText(
            _T("面板是一条命令跑到底，网络一抖就容易断。\n"
               "最稳的办法：双击安装目录里的「一键安装依赖.bat」，卡在哪一步黑窗口会写清楚。\n\n"
               "文件就在：\n%s") % str(bat))
        if bat.exists():
            b_run = box.addButton(_T("现在帮我运行它"), QMessageBox.AcceptRole)
        else:
            b_run = box.addButton(_T("打开安装目录"), QMessageBox.AcceptRole)
        box.addButton(_T("我自己来"), QMessageBox.RejectRole)
        # 这里以前是 box.exec()：模态框一弹，整个面板（连带桌宠）都定在那儿等点，
        # 用户看到的就是"第一次启动又要等很久"。改成非模态，点不点都不影响后面。
        def _picked(btn):
            try:
                if btn is b_run:
                    if bat.exists():
                        os.startfile(str(bat))
                        self._log("已启动 一键安装依赖.bat")
                    else:
                        os.startfile(str(BASE))
            except Exception as e:
                self._log("打不开：%s" % e)
            try:
                box.close()
            except Exception:
                pass
        box.buttonClicked.connect(_picked)
        box.setWindowModality(Qt.NonModal)
        self._bat_box = box
        box.show()
        box.raise_()

    def run_bat(self):
        """顶部「一键BAT」：不管面板，直接跑安装目录里的备用脚本。"""
        bat = self._bat_file()
        if not bat.exists():
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self, _T("没找到备用脚本"),
                _T("这个安装包里没有「一键安装依赖.bat」。\n\n"
                   "两个办法：\n"
                   "1) 重新装一次新版安装包（带 bat 的那个）；\n"
                   "2) 或者就在这个面板里点「安装勾选」，一项一项装。"))
            self._log("没找到 %s" % bat)
            return
        r = QMessageBox.question(
            self, _T("确认运行一键安装脚本"),
            _T("会打开一个黑窗口跑「一键安装依赖.bat」：\n"
               "展开便携 Python → 装 pip → 按清单装 100 多个包。\n\n"
               "黑窗口里会一步步写进度，装完按任意键关闭；中途别关它。\n\n继续吗？"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            self._hint("没运行")
            return
        try:
            os.startfile(str(bat))
            self._hint("已打开一键安装窗口（黑窗口里看进度）")
            self._log("已启动 %s" % bat.name)
        except Exception as e:
            self._hint("启动失败：%s", e)

    # ---- 安装 ----
    def one_click(self):
        """源码版：直接拉 一键安装.bat。
        安装包版：没有 bat，就把该装的运行库全勾上，在这儿一条条联网装。"""
        bat = BASE / "一键安装.bat"
        if bat.exists() and not FROZEN:
            if self._proc is not None and self._proc.poll() is None:
                self._hint("还有任务在跑，先点「停止」")
                return
            self._hint("已打开一键安装窗口")
            self._log("\n▶ 启动 一键安装.bat —— 弹出黑窗口，跟着里面的提示按回车就行")
            try:
                os.startfile(str(bat))
            except Exception as e:
                self._log("✘ 启动失败：%s" % e)
                self._hint("启动失败，见下面日志")
            return
        # —— 安装包版 ——
        if not self._confirm_start(_T("一键装运行库（整套环境依赖，含 torch 约 2.5 GB）"), _T("约 6 GB")):
            return
        if not python_exe():
            self._hint("第一次装：正在准备下载环境…")
            ensure_engine(self._log)
        if not python_exe():
            QMessageBox.information(self, _T("下载环境没准备好"),
                _T("没能展开便携 Python，装不了东西。\n\n"
                   "检查两处：\n"
                   "· 安装目录里有没有 runtime\\python-embed.zip\n"
                   "· 杀毒软件有没有拦（第一次运行常被拦）"))
            return
        n = 0
        for it in self._rows:
            gi = it.data(0, Qt.UserRole)
            grp, name, fn, fix, note = ITEMS[gi]
            if not fix or "环境" not in grp:
                continue
            # fix 可能是函数，也可能是一串命令 —— 只有命令才有 [0]
            if (not callable(fix)) and str(fix[0]).lower() == "winget":
                continue
            it.setCheckState(0, Qt.Checked)
            n += 1
        self._log("\n▶ 一键安装：把 %d 项运行库都勾上了（模型不自动勾，几个 G 自己决定）" % n)
        self.install_checked()

    # ---- 删模型（腾磁盘）----
    def delete_models(self):
        picks = []
        for it in self._rows:
            if it.checkState(0) != Qt.Checked:
                continue
            gi = it.data(0, Qt.UserRole)
            if gi is None:                     # 分隔行
                continue
            grp, name, fn, fix, note = ITEMS[gi]
            if "模型" not in grp:
                continue
            p = model_path(name)
            if p is not None and p.exists() and safe_to_delete(p):
                picks.append((name, p))
            elif name in OLLAMA_TAGS and ollama_exe() and _chk_ol(OLLAMA_TAGS[name], name, 1)[0]:
                picks.append((name, OLLAMA_TAGS[name]))      # 第二项是 ollama tag
        if not picks:
            self._hint("先在【模型 · 权重】里勾上要删的（运行库不在这儿删）")
            self._log("· 「删模型」只处理模型权重的勾选；运行库是 Python 包，要卸请用 pip。")
            return
        total = sum(_dir_size_mb(p) if isinstance(p, Path) else OLLAMA_SIZE.get(p, 0.0) * 1024
                    for _n, p in picks)
        names = "、".join(n for n, _p in picks)
        r = QMessageBox.question(
            self, _T("删模型"),
            _T("确定删掉这些权重吗？\n\n%s\n\n合计约 %.1f GB，删了以后要用得重新下。")
            % (names, total / 1024),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            self._hint("没删")
            return
        ok, fail = 0, 0
        for name, p in picks:
            try:
                if isinstance(p, str):                 # ollama 里的模型：ollama rm
                    r2 = subprocess.run([ollama_exe(), "rm", p], capture_output=True,
                                        text=True, timeout=180, creationflags=0x08000000,
                                        encoding="utf-8", errors="replace")
                    if r2.returncode != 0:
                        raise RuntimeError((r2.stderr or r2.stdout or "ollama rm 失败")[:80])
                else:
                    shutil.rmtree(p)
                ok += 1
                self._log("✔ 已删 %s（%s）" % (name, p))
            except Exception as e:
                fail += 1
                self._log("✘ 删 %s 失败：%s（克隆/模型服务在用它的话先关掉）" % (name, str(e)[:80]))
        self._hint("删了 %d 个，释放约 %.1f GB%s", (ok, total / 1024, ("，%d 个没删掉" % fail) if fail else ""))
        self.check_all()

    # ---- 依赖/模型专用联网小门 ----
    def _sync_net_btn(self):
        on = env_net_on()
        self.b_net.setText(_T("依赖联网：开") if on else _T("依赖联网：关"))
        self.b_net.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;border-radius:7px;"
            "padding:5px 10px;font-weight:bold;}"
            % (("#1d3a2a", "#a9f0c4", "#2f6b4a") if on else ("#3a1f24", "#f0b3b8", "#6b2f38")))
        self.b_net.update()

    def toggle_net_door(self):
        want = not env_net_on()
        if not want:
            r = QMessageBox.question(
                self, _T("关掉依赖联网？"),
                _T("关掉之后，这个面板里的「安装勾选」「一键装运行库」「下载模型」都不会联网，"
                   "一律装不上。\n\n它只影响本面板，不影响主程序那颗「联网」灯。\n\n确定关掉吗？"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                self._hint("依赖联网还是开着的")
                return
        NET_DOOR["on"] = want
        cfg = getattr(self.parent(), "cfg", None)
        if isinstance(cfg, dict):
            cfg["env_net"] = bool(want)
            try:
                import pet as _p
                _p.save_cfg(cfg)
            except Exception:
                pass
        self._sync_net_btn()
        if want:
            self._log("· 依赖联网已打开：面板可以下载 / 安装了（主程序联网灯不受影响）")
            self._hint("依赖联网已打开")
        else:
            self._log("· 依赖联网已关闭：面板不再联网，装不了任何东西")
            self._hint("依赖联网已关闭（要装东西先点开它）")

    def _confirm_start(self, what, gb_hint=""):
        """开始装之前先确认一次：既防误点，也把「别中途关」说在前面。"""
        if not env_net_on():
            r = QMessageBox.question(
                self, _T("依赖联网是关的"),
                _T("「依赖联网」现在是关的，装不了任何东西。\n\n要不要先打开它？"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r != QMessageBox.Yes:
                return False
            NET_DOOR["on"] = True
            cfg = getattr(self.parent(), "cfg", None)
            if isinstance(cfg, dict):
                cfg["env_net"] = True
                try:
                    import pet as _p
                    _p.save_cfg(cfg)
                except Exception:
                    pass
            self._sync_net_btn()
        extra = (_T("\n预计占用磁盘：%s") % gb_hint) if gb_hint else ""
        r = QMessageBox.question(
            self, _T("确认开始安装"),
            _T("即将开始：%s%s\n\n"
               "装的过程中程序要一直联网下载、解包，可能很久（torch 一项就有 2.5 GB）。\n"
               "请别关掉这个面板、也别退出桌宠——中途断开会留下装一半的环境，下次还得重来。\n\n"
               "现在开始吗？") % (what, extra),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            self._hint("已取消")
            return False
        return True

    def closeEvent(self, e):
        """正在装的时候关窗口要先问一句，默认「不关」。"""
        if BUSY.get("on") or self._busy:
            r = QMessageBox.question(
                self, _T("正在安装"),
                _T("依赖 / 模型还在装，现在关掉会中断，可能留下装一半的文件。\n\n"
                   "要中断并关闭吗？"),
                QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                self._log("· 正在安装，窗口先不关")
                return
            try:
                self.stop_all()
            except Exception:
                pass
            BUSY["on"] = False
        e.accept()

    def install_checked(self):
        # 先保证有个能 pip 的 python：全功能版第一次点安装会自动展开便携环境
        py = python_exe()
        if not py:
            self._hint("第一次装：正在准备下载环境…")
            self._log("· 要先展开便携 Python（这样才有 pip），稍等…")
            ensure_engine(self._log)
            py = python_exe()
        exe_only = not py
        picks = []
        for it in self._rows:
            if it.checkState(0) != Qt.Checked:
                continue
            gi = it.data(0, Qt.UserRole)
            if gi is None:                     # 分隔行
                continue
            grp, name, fn, fix, note = ITEMS[gi]
            if not fix:
                self._log("· %s 没有自动安装，需手动处理（%s）" % (name, note))
                continue
            if callable(fix):
                picks.append((gi, name, fix))
                continue
            if exe_only and not str(fix[0]).lower().endswith("winget"):
                self._log("· %s 装不了：这台机器还没有下载环境（见上面的报错）" % name)
                continue
            picks.append((gi, name, fix))
        if not picks:
            self._hint("下载环境没准备好，装不了" if exe_only else "没勾任何可自动安装的条目")
            return
        # 装之前确认一次（防误点 + 提前说清「别中途关」）
        _names = "、".join(n for _gi, n, _f in picks)
        if not self._confirm_start(_names[:110] + ("…" if len(_names) > 110 else "")):
            return
        self._stop_flag = False
        self.b_go.setEnabled(False)
        global _PROG_FN
        _PROG_FN = lambda p, t: self.sig.prog.emit(int(p), str(t))
        self._live_st = None
        self._live_pct = None
        self._live_text = ""
        self._live_line = ""
        self._busy = True
        BUSY["on"] = True
        self._beat_sec = 0
        self._beat_text = ""
        self.prg.setRange(0, 0)
        self.prg.show()
        self._beat_t.start()
        self._hint("开始安装 %d 项…", len(picks))

        def work():
            fails = []

            # 排序：① 便携 Python + pip 最先（后面全靠它）→ 其它件并行跑 → torch 压到最后（2.7 GB）
            def rank(it):
                nm = it[1]
                if nm.startswith("①") or "便携 Python" in nm:
                    return 0
                if "torch" in nm.lower():
                    return 9
                return 5

            seq = sorted(picks, key=rank)
            first = [x for x in seq if rank(x) == 0]
            mids = [x for x in seq if rank(x) == 5]
            last = [x for x in seq if rank(x) == 9]
            if last:
                self.sig.log.emit("· 顺序：先把小件装完（%d 项，最多 3 路同时跑），torch 最后单独装" % len(mids))

            def run_cmd(name, cmd):
                """跑一条命令，边跑边把进度行打到日志里。"""
                cmd = [py if str(x) == "{PY}" else str(x) for x in cmd]
                if "pip" in cmd and "install" in cmd:
                    if "--timeout" not in cmd:
                        cmd += ["--timeout", "60", "--retries", "5"]
                pip_like = ("pip" in cmd and "install" in cmd)
                lock = _PIP_LOCK if pip_like else None
                if lock:
                    lock.acquire()          # 同一套 site-packages 不能被两条 pip 同时写
                self.sig.log.emit("\n▶ %s\n$ %s" % (name, " ".join(cmd)))
                tail = []
                try:
                    env = dict(os.environ, PYTHONIOENCODING="utf-8",
                               HF_ENDPOINT="https://hf-mirror.com")
                    p = subprocess.Popen(cmd, cwd=str(BASE), env=env,
                                         stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True,
                                         encoding="utf-8", errors="replace",
                                         creationflags=0x08000000)
                    with _PROCS_LOCK:
                        self._procs.add(p)
                    for line in p.stdout:
                        if self._stop_flag:
                            break
                        line = line.rstrip()
                        if not line.strip():
                            continue
                        tail.append(line)
                        if len(tail) > 60:
                            tail.pop(0)
                        if ("%" in line or "MB" in line or "GB" in line
                                or "Successfully" in line or "ERROR" in line
                                or "error" in line or "Downloading" in line
                                or "Installing" in line):
                            self.sig.log.emit(line[-200:])
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        self.sig.log.emit("（这条命令自己没退出，已经掐掉）")
                        try:
                            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        except Exception:
                            pass
                    rc = p.returncode
                    self.sig.log.emit("✔ %s 结束（返回码 %s）" % (name, rc))
                    if rc != 0:
                        self.sig.log.emit("---- 最后几行（真正的原因就在这）----")
                        for t in tail[-25:]:
                            self.sig.log.emit("   " + t[-200:])
                        self.sig.log.emit("---- 上面就是报错 ----")
                    return rc == 0
                except Exception as e:
                    self.sig.log.emit("✘ %s 失败：%s" % (name, e))
                    return False
                finally:
                    with _PROCS_LOCK:
                        self._procs.discard(locals().get("p"))
                    if lock:
                        lock.release()

            def run_one(gi, name, fix):
                if self._stop_flag:
                    return None
                if callable(fix):
                    self.sig.log.emit("\n▶ %s" % name)
                    try:
                        ok = bool(fix(self.sig.log.emit))
                    except Exception as e:
                        self.sig.log.emit("✘ %s 失败：%s" % (name, e))
                        return False
                    self.sig.log.emit("✔ %s 结束" % name if ok else "✘ %s 没成功" % name)
                    return ok
                return run_cmd(name, fix)

            def collect(pairs):
                for nm, ok in pairs:
                    if ok is None:
                        continue
                    if not ok:
                        fails.append(nm)

            # ① 先单独装便携 Python
            collect([(n, run_one(g, n, f)) for g, n, f in first])
            # ② 中间的并行：最多 3 路（pip 之间会因为锁排队，纯下载的各跑各的）
            if mids and not self._stop_flag:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=min(3, len(mids))) as ex:
                    futs = [(n, ex.submit(run_one, g, n, f)) for g, n, f in mids]
                    collect([(n, fu.result()) for n, fu in futs])
            # ③ torch 最后
            for g, n, f in last:
                if self._stop_flag:
                    break
                collect([(n, run_one(g, n, f))])
            if self._stop_flag:
                self.sig.log.emit("已停止")
            self._last_fails = fails
            self._busy = False
            BUSY["on"] = False
            if fails:
                self.sig.log.emit("\n有 %d 项没装上：%s" % (len(fails), "、".join(fails)))
                self.sig.log.emit("→ 最稳的补装办法：点上面的「一键BAT」，或双击安装目录里的 一键安装依赖.bat")
                self.sig.done.emit("有 %d 项没装上，建议改用「一键BAT」" % len(fails))
            else:
                self.sig.log.emit("\n全部处理完，重新检测一遍看结果")
                self.sig.done.emit("装完了，点「检测」复核")

        threading.Thread(target=work, daemon=True).start()
        self._install_thread = threading.Thread  # 占位保持引用

    def stop_all(self):
        self._stop_flag = True
        self._busy = False
        BUSY["on"] = False
        killed = 0
        with _PROCS_LOCK:
            procs = list(self._procs)
        if self._proc is not None:
            procs.append(self._proc)
        for p in procs:
            if p is None or p.poll() is not None:
                continue
            try:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                killed += 1
            except Exception:
                pass
        self._log("已发停止信号（掐掉 %d 条命令）" % killed if killed else "当前没有在跑的任务")
        self.b_go.setEnabled(True)
        self._hint("已停止")


_OPEN = []


def retranslate_open():
    """主程序切语言时调一下：把还开着的面板整套重翻"""
    for d in list(_OPEN):
        try:
            d.retranslate()
        except Exception:
            pass


def open_env_dialog(parent=None, auto=True):
    dlg = EnvDialog(parent, auto=auto)
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    return dlg
