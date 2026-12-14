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
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtGui import QColor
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
        return False, "还没展开（装的时候会自动展开，也能点这里补）"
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
        return False, "python 起不来：%s" % (err or "未知")
    ok = bool(d.get("pip"))
    if ok:
        return True, "Python %s / pip %s" % (d.get("v"), d["pip"])
    return False, "Python %s 在，但没有 pip（点安装补上）" % d.get("v")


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
            return False, "torch 起不来：%s" % (err or "未知")
        if d.get("err") or not d.get("v"):
            return False, "还没装 torch（点安装，约 2.5GB）"
        if d.get("cuda"):
            return True, "torch %s（CUDA 可用 %s）" % (d["v"], d.get("gpu"))
        return True, "torch %s 能跑；CUDA 没用上（纯 CPU，慢些，想修点安装）" % d["v"]
    try:
        import torch
        v = torch.__version__
        if torch.cuda.is_available():
            return True, "torch %s（CUDA 可用 %s）" % (v, torch.cuda.get_device_name(0)[:30])
        return True, "torch %s 能跑；CUDA 没用上（纯 CPU，慢些）" % v
    except Exception:
        return False, "还没装 torch（点安装，约 2.5GB）"


def _chk_audio():
    ok = _has_mod("torchaudio") and _has_mod("soundfile")
    return ok, "语音读写 %s" % ("就绪" if ok else "缺 torchaudio / soundfile")


def _chk_all():
    """关键件齐了就绿；缺的只是训练/界面类附属包，也照样算能用。"""
    key = ["f5_tts", "vocos", "x_transformers", "ema_pytorch", "hydra",
           "faster_whisper", "edge_tts", "soundfile", "soundcard", "transformers"]
    nice = ["gradio", "datasets", "librosa", "einx", "tqdm", "matplotlib"]
    d = _probe(key + nice)
    miss_key = [n for n in key if not d.get(n)]
    miss_nice = [n for n in nice if not d.get(n)]
    if not miss_key and not miss_nice:
        return True, "全部依赖 已装齐（和源码版一致）"
    if not miss_key:
        return True, "主要依赖齐了（少 %d 个附属包：%s）" % (
            len(miss_nice), " / ".join(miss_nice[:3]))
    return False, "还差关键 %d 项：%s（点安装补）" % (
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
            return True, "F5-TTS 运行库 可用（声音克隆就绪）"
        if d and d.get("e") and "No module named" not in d["e"]:
            return True, "F5-TTS 已装（自检提示：%s）" % d["e"]
    ok = _has_mod("f5_tts") and _has_mod("vocos")
    return ok, "F5-TTS 运行库 已装" if ok else "F5-TTS 还没装（点安装，会照源码版装齐）"

def _chk_whisper():
    ok = _has_mod("faster_whisper")
    return ok, "语音识别库 %s" % ("已装" if ok else "未装")


def _chk_tf():
    ok = _has_mod("transformers")
    return ok, "transformers %s" % ("已装" if ok else "未装")


def _chk_ffmpeg():
    p = shutil.which("ffmpeg")
    return bool(p), ("ffmpeg 就绪" if p else "PATH 里找不到 ffmpeg")


def _chk_qt():
    if FROZEN:
        return True, "界面库 PySide6 已内置（exe 自带，不用装）"
    ok = _has_mod("PySide6")
    return ok, "界面库 PySide6 %s" % ("已装" if ok else "未装")


def _chk_f5w():
    ok = _has_weight(HF_HUB / "models--SWivid--F5-TTS")
    mb = _dir_size_mb(HF_HUB / "models--SWivid--F5-TTS") if ok else 0
    return ok, ("F5-TTS 权重 %.0f MB" % mb) if ok else "F5-TTS 权重没下（约 1.3GB）"


def _chk_whisperw():
    d = MODELS / "whisper"
    mb = _dir_size_mb(d)
    return mb > 20, ("whisper 权重 %.0f MB" % mb) if mb > 20 else "whisper 权重没下"


def _chk_model(name, label, need_gb=3.0):
    d = MODELS / name
    mb = _dir_size_mb(d)
    ok = mb > need_gb * 1024 * 0.6
    return ok, ("%s %.1f GB" % (label, mb / 1024)) if ok else "%s 没下完（%.1f GB）" % (label, mb / 1024)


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
        return False, "还没装 ollama（点安装，约 700MB；7B/14B/32B 全靠它跑）"
    if _ollama_port_up():
        return True, "ollama 就绪%s（服务在跑 11434）" % (("　" + ver) if ver else "")
    return True, "ollama 装了%s；服务没起（点安装会帮你起）" % (("　" + ver) if ver else "")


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
        return False, "%s 没下（这台还没装 ollama，点安装会先装它）" % label
    got = _ollama_models()
    base = tag.split(":")[0]
    for n in got:
        if n == tag or n == base + ":latest":
            return True, "%s 已有（ollama %s）" % (label, n)
    return False, "%s 没下（约 %.0f GB）" % (label, gb)


def _ollama_pull(tag, log=None):
    """用本地 API 拉模型：ollama 的命令行在管道里一句进度都不吐，
    只有 /api/pull 的流里有真实字节数，才能算百分比。"""
    import json as _j
    import urllib.request as _u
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
          "lb": 0, "sp": 0.0,
          "known": set(glob.glob(os.path.join(tmpdir, "pip-unpack-*")))}

    def _sz(txt):
        m2 = re.match(r"([0-9.]+)\s*([kKMG]?)i?B", txt.strip())
        if not m2:
            return 0
        u = m2.group(2).upper()
        return int(float(m2.group(1)) * {"": 1, "K": 1024, "M": 1048576,
                                         "G": 1073741824}.get(u, 1))

    st["last_out"] = time.time()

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
                for dd in glob.glob(os.path.join(tmpdir, "pip-unpack-*")):
                    if dd in st["known"]:
                        continue
                    for root, _dirs, files in os.walk(dd):
                        for f in files:
                            try:
                                cur += os.path.getsize(os.path.join(root, f))
                            except OSError:
                                pass
            except Exception:
                pass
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
                    _emit_prog(pct, "正在下载 %s　%d%%（%.1f / %.1f MB）%s"
                               % (st["name"] or "", pct, mb, tot / 1048576.0, sp_txt))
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
        mm = re.search(r"Downloading\s+(\S+?)\s*\(([0-9.]+\s*[kKMG]?i?B)\)", s)
        if mm:
            last_dl = mm.group(1)[:46]
            last_pct = -3
            st["name"] = last_dl
            st["total"] = _sz(mm.group(2))
            st["peak"] = 0
            st["last"] = -2
            st["known"] = set(glob.glob(os.path.join(tmpdir, "pip-unpack-*")))
            _emit_prog(-1, "正在下载 %s（%s）" % (last_dl, mm.group(2)))
            log(s[-200:])
            return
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


def _pip(args, log, timeout=1800):
    """跑一次 pip install，参数拼在后面。"""
    py = python_exe()
    if not py:
        log("✘ 还没有便携 Python，先勾第一项装上它")
        return 1
    return _run_stream([py, "-m", "pip", "install", "--no-warn-script-location",
                        "--timeout", "60", "--retries", "5"] + list(args), log, timeout)


def _fix_torch(log=None):
    """torch + torchaudio，CUDA 12.8 版；已经装好 CUDA 版就跳过。"""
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
    log("▶ 装 torch + torchaudio（CUDA 12.8，约 2.5GB，慢）")
    rc = _pip(["--no-deps", "torch==2.11.0+cu128", "torchaudio==2.11.0+cu128",
               "--index-url", CUDA_INDEX], log, timeout=3600)
    if rc != 0:
        log("⚠ CUDA 版没装上，退回 CPU 版（能用，但慢）")
        rc = _pip(["--no-deps", "torch", "torchaudio",
                   "--index-url", "https://download.pytorch.org/whl/cpu"], log, timeout=3600)
    return rc == 0


def _fix_all(log=None):
    """照源码版把整套依赖联网装齐（requirements-engine.txt，179 个包）。"""
    log = log or (lambda s: None)
    if not python_exe():
        ensure_engine(log)
    if not python_exe():
        log("✘ 便携 Python 没准备好，先装第一项")
        return False
    ok_t = _fix_torch(log)
    if REQ_FILE.exists():
        log("▶ 装全部依赖（照源码版清单，179 个包，慢慢等）")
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
    ITEMS.append(("环境  ·  运行库", "torch（CUDA 版）", _chk_torch,
                  ["{PY}", "-m", "pip", "install", "--force-reinstall", "--no-deps",
                   "torch==2.11.0+cu128", "torchaudio==2.11.0+cu128", "--index-url", CUDA_INDEX],
                  "显卡算力，装错了会退回 CPU"))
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
    ITEMS.append(("环境  ·  运行库", "ffmpeg", _chk_ffmpeg,
                  ["winget", "install", "--id", "Gyan.FFmpeg", "-e", "--silent",
                   "--accept-package-agreements", "--accept-source-agreements"],
                  "音视频转码；用 winget 装，装完要重开程序才认 PATH"))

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


class EnvDialog(QDialog):
    def __init__(self, parent=None, auto=True):
        super().__init__(parent)
        # 默认的 Qt.Dialog 在 Windows 上只有一个 ✕，这里要回最小化和最大化
        self.setWindowFlags(Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
                            | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
                            | Qt.WindowCloseButtonHint)
        self.setWindowTitle("环境与模型检测  v1.0")
        self.resize(860, 620)
        self.setStyleSheet(DARK)
        self._proc = None
        self._stop_flag = False
        self.sig = _Sig()
        self.sig.row.connect(self._set_row)
        self.sig.log.connect(self._log)
        self.sig.done.connect(self._on_done)
        self.sig.prog.connect(self._on_prog)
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
        self.lb = QLabel("缺的已经自动勾好，点「安装勾选」补齐；想一次装全就点「一键安装」")
        bar.addWidget(self.lb, 1)
        self.b_check = QPushButton("检测")
        self.b_stop = QPushButton("停止")
        self.b_one = QPushButton("一键安装")
        self.b_one.setObjectName("go2")
        self.b_one.setMinimumWidth(96)
        self.b_go = QPushButton("安装勾选")
        self.b_go.setObjectName("go")
        self.b_go.setMinimumWidth(110)
        self.b_del = QPushButton("删模型")
        self.b_del.setObjectName("del")
        self.b_del.setToolTip("删掉勾选的模型权重，腾磁盘；以后能重新下")
        self.b_bat = QPushButton("一键BAT")
        self.b_bat.setObjectName("go2")
        self.b_bat.setToolTip("面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」")
        self.b_bat.setMinimumWidth(90)
        for b in (self.b_check, self.b_stop, self.b_one, self.b_bat, self.b_del, self.b_go):
            bar.addWidget(b)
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
        self.tree.setHeaderLabels(["勾选", "条目", "状态", "说明"])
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
            self.b_one.setText("一键装运行库")
            self.lb.setText("面板装不上就点「一键BAT」，跑安装目录里的 一键安装依赖.bat")

        self._rows = []
        self._build_tree()
        py0 = python_exe()
        if py0:
            self._log("下载环境：%s" % py0)
        elif FROZEN:
            self._log("下载环境：还没展开（点「安装勾选」会自动从 runtime 展开便携 Python）")
        if auto:
            self.check_all()
        else:
            # 首次启动自动弹出来时先不动手：全量检测要逐个起子进程（十几项、半分钟），
            # 一开就扫会让人觉得"卡住了"。点「检测」再跑。
            self.lb.setText("点「检测」看看现在缺什么；缺的勾上再点「安装勾选」")

    # ---- 表格 ----
    def _build_tree(self):
        self.tree.clear()
        self._rows = []
        groups = {}
        for gi, (grp, name, fn, fix, note) in enumerate(ITEMS):
            g = groups.get(grp)
            if g is None:
                _title = grp + ("　（★ 是按显存挑的推荐项）" if "模型" in grp else "")
                g = QTreeWidgetItem(self.tree, [_title, "", "", ""])
                f = g.font(0)
                f.setBold(True)
                g.setFont(0, f)
                g.setForeground(0, QColor(G0 if "环境" in grp else G1))
                g.setExpanded(True)
                g.setFirstColumnSpanned(True)
                groups[grp] = g
            it = QTreeWidgetItem(g, ["", name, "待检测…", note])
            if fn is None:                     # 分隔行：一条灰线，不勾不测
                it.setFirstColumnSpanned(True)
                it.setFlags(Qt.NoItemFlags)
                it.setText(0, name)
                it.setText(1, "")
                it.setText(2, "")
                it.setText(3, "")
                it.setForeground(0, QColor("#7b8398"))
                _f2 = it.font(0)
                _f2.setItalic(True)
                it.setFont(0, _f2)
                self._rows.append(it)
                continue
            it.setToolTip(1, name)
            it.setToolTip(3, note)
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
            it.setText(2, text)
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
            self.lb.setText("正在装，别关窗口…")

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
        self.lb.setText("正在检测…")
        self.b_check.setEnabled(False)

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
        self.lb.setText(msg)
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
        """安装版找 一键安装依赖.bat，源码版退回原来的 install.bat。"""
        for n in ("一键安装依赖.bat", "install.bat"):
            p = BASE / n
            if p.exists():
                return p
        return BASE / "一键安装依赖.bat"

    def _offer_bat(self, names):
        from PySide6.QtWidgets import QMessageBox
        bat = self._bat_file()
        box = QMessageBox(self)
        box.setWindowTitle("这几项没装上")
        box.setIcon(QMessageBox.Warning)
        box.setText("面板里有 %d 项没装成功：\n\n· %s" % (len(names), "\n· ".join(names[:6])))
        box.setInformativeText(
            "面板是一条命令跑到底，网络一抖就容易断。\n"
            "最稳的办法：双击安装目录里的「一键安装依赖.bat」，卡在哪一步黑窗口会写清楚。\n\n"
            "文件就在：\n%s" % str(bat))
        if bat.exists():
            b_run = box.addButton("现在帮我运行它", QMessageBox.AcceptRole)
        else:
            b_run = box.addButton("打开安装目录", QMessageBox.AcceptRole)
        box.addButton("我自己来", QMessageBox.RejectRole)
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
                self, "没找到备用脚本",
                "这个安装包里没有「一键安装依赖.bat」。\n\n"
                "两个办法：\n"
                "1) 重新装一次新版安装包（带 bat 的那个）；\n"
                "2) 或者就在这个面板里点「安装勾选」，一项一项装。")
            self._log("没找到 %s" % bat)
            return
        try:
            os.startfile(str(bat))
            self.lb.setText("已打开一键安装窗口（黑窗口里看进度）")
            self._log("已启动 %s" % bat.name)
        except Exception as e:
            self.lb.setText("启动失败：%s" % e)

    # ---- 安装 ----
    def one_click(self):
        """源码版：直接拉 install.bat。
        安装包版：没有 bat，就把该装的运行库全勾上，在这儿一条条联网装。"""
        bat = BASE / "install.bat"
        if bat.exists() and not FROZEN:
            if self._proc is not None and self._proc.poll() is None:
                self.lb.setText("还有任务在跑，先点「停止」")
                return
            self.lb.setText("已打开一键安装窗口")
            self._log("\n▶ 启动 install.bat —— 弹出黑窗口，跟着里面的提示按回车就行")
            try:
                os.startfile(str(bat))
            except Exception as e:
                self._log("✘ 启动失败：%s" % e)
                self.lb.setText("启动失败，见下面日志")
            return
        # —— 安装包版 ——
        if not python_exe():
            self.lb.setText("第一次装：正在准备下载环境…")
            ensure_engine(self._log)
        if not python_exe():
            QMessageBox.information(self, "下载环境没准备好",
                "没能展开便携 Python，装不了东西。\n\n"
                "检查两处：\n"
                "· 安装目录里有没有 runtime\\python-embed.zip\n"
                "· 杀毒软件有没有拦（第一次运行常被拦）")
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
            self.lb.setText("先在【模型 · 权重】里勾上要删的（运行库不在这儿删）")
            self._log("· 「删模型」只处理模型权重的勾选；运行库是 Python 包，要卸请用 pip。")
            return
        total = sum(_dir_size_mb(p) if isinstance(p, Path) else OLLAMA_SIZE.get(p, 0.0) * 1024
                    for _n, p in picks)
        names = "、".join(n for n, _p in picks)
        r = QMessageBox.question(
            self, "删模型",
            "确定删掉这些权重吗？\n\n%s\n\n合计约 %.1f GB，删了以后要用得重新下。"
            % (names, total / 1024),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            self.lb.setText("没删")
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
        self.lb.setText("删了 %d 个，释放约 %.1f GB%s"
                        % (ok, total / 1024, ("，%d 个没删掉" % fail) if fail else ""))
        self.check_all()

    def install_checked(self):
        # 先保证有个能 pip 的 python：全功能版第一次点安装会自动展开便携环境
        py = python_exe()
        if not py:
            self.lb.setText("第一次装：正在准备下载环境…")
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
            self.lb.setText("下载环境没准备好，装不了" if exe_only else "没勾任何可自动安装的条目")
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
        self._beat_sec = 0
        self._beat_text = ""
        self.prg.setRange(0, 0)
        self.prg.show()
        self._beat_t.start()
        self.lb.setText("开始安装 %d 项…" % len(picks))

        def work():
            fails = []
            for gi, name, fix in picks:
                if self._stop_flag:
                    self.sig.log.emit("已停止")
                    break
                if callable(fix):
                    self.sig.log.emit("\n▶ %s" % name)
                    try:
                        ok = bool(fix(self.sig.log.emit))
                    except Exception as e:
                        self.sig.log.emit("✘ %s 失败：%s" % (name, e))
                        fails.append(name)
                    else:
                        self.sig.log.emit("✔ %s 结束" % name if ok else "✘ %s 没成功" % name)
                        if not ok:
                            fails.append(name)
                    continue
                cmd = [py if str(x) == "{PY}" else str(x) for x in fix]
                # pip 默认超时太短，虚拟机动不动就断；这里统一放宽
                if "pip" in cmd and "install" in cmd:
                    if "--timeout" not in cmd:
                        cmd += ["--timeout", "60", "--retries", "5"]
                self.sig.log.emit("\n▶ %s\n$ %s" % (name, " ".join(cmd)))
                tail = []
                try:
                    env = dict(os.environ, PYTHONIOENCODING="utf-8",
                               HF_ENDPOINT="https://hf-mirror.com")
                    self._proc = subprocess.Popen(cmd, cwd=str(BASE), env=env,
                                                  stdout=subprocess.PIPE,
                                                  stderr=subprocess.STDOUT, text=True,
                                                  encoding="utf-8", errors="replace",
                                                  creationflags=0x08000000)
                    for line in self._proc.stdout:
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
                        self._proc.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        if self._stop_flag:
                            pass
                        self.sig.log.emit("（这条命令自己没退出，已经掐掉）")
                        try:
                            subprocess.run(["taskkill", "/PID", str(self._proc.pid), "/T", "/F"],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        except Exception:
                            pass
                    rc = self._proc.returncode
                    self.sig.log.emit("✔ %s 结束（返回码 %s）" % (name, rc))
                    if rc != 0:
                        fails.append(name)
                        self.sig.log.emit("---- 最后几行（真正的原因就在这）----")
                        for t in tail[-25:]:
                            self.sig.log.emit("   " + t[-200:])
                        self.sig.log.emit("---- 上面就是报错 ----")
                except Exception as e:
                    self.sig.log.emit("✘ %s 失败：%s" % (name, e))
                    fails.append(name)
                finally:
                    self._proc = None
            self._last_fails = fails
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
        p = self._proc
        if p and p.poll() is None:
            try:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
            self._log("已发停止信号")
        else:
            self._log("当前没有在跑的任务")
        self.b_go.setEnabled(True)
        self.lb.setText("已停止")


def open_env_dialog(parent=None, auto=True):
    dlg = EnvDialog(parent, auto=auto)
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    return dlg
