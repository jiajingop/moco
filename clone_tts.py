# -*- coding: utf-8 -*-
"""用你的声音说话 —— 本地零样本克隆 TTS（F5-TTS）

原理：不需要训练。给它 5～15 秒你说话的录音 + 那段话的文字，它就能用你的音色念任何句子。
所以「聊一会儿」就够：桌宠会把你每次说话的声音攒起来，攒够就拼成一段参考音。

两种用法：
  1) 常驻服务（桌宠默认这么用，模型只加载一次）
     python clone_tts.py --serve --port 11435
  2) 一次性合成（测试用）
     python clone_tts.py --text "你好呀" --ref voice_samples/master_ref.wav

模型下载：首次运行会从镜像拉 F5TTS_v1_Base（约 1.3GB），放在 models/F5-TTS。
"""
import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "voice_out"
OUT_DIR.mkdir(exist_ok=True)

# 国内镜像，先设了再说（f5-tts 用 huggingface_hub 拉权重）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

_state = {"api": None, "lock": threading.Lock(), "ref": None, "ref_text": ""}


def _stub_torchaudio():
    """优先用真的 torchaudio：vocos 的 mel 前端离不开它的 transforms/functional。
    但它的读写走 torchcodec，这台机器的 DLL 加载不了，所以把 load/save 接到 soundfile；
    万一整个 torchaudio 都 import 不起来，才退化成最小实现。"""
    import sys
    import types

    import soundfile as sf
    import torch

    try:
        import torchaudio as ta

        def _load(path, **kw):
            d, sr = sf.read(str(path), dtype="float32", always_2d=True)
            return torch.from_numpy(d.T.copy()), sr

        def _save(path, wav, sr, **kw):
            a = wav.detach().cpu().numpy()
            if a.ndim == 2:
                a = a.T
            sf.write(str(path), a, int(sr))

        ta.load = _load
        ta.save = _save
        print("[克隆] torchaudio 已接管读写（soundfile 顶上）", flush=True)
        return
    except Exception as e:
        print("[克隆] torchaudio 用不了，退回内置实现：%r" % (e,), flush=True)

    ta = types.ModuleType("torchaudio")

    def load(path, **kw):
        d, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return torch.from_numpy(d.T.copy()), sr

    class Resample:
        def __init__(self, orig_freq, new_freq, **kw):
            self.orig, self.new = int(orig_freq), int(new_freq)

        def __call__(self, w):
            if self.orig == self.new:
                return w
            n = max(1, int(round(w.shape[-1] * self.new / self.orig)))
            return torch.nn.functional.interpolate(
                w.unsqueeze(0), size=n, mode="linear", align_corners=False).squeeze(0)

    ta.load = load
    ta.transforms = types.SimpleNamespace(Resample=Resample)

    # vocos 会 from torchaudio.functional import _hz_to_mel, _mel_to_hz，得补上这个子模块
    import math

    fun = types.ModuleType("torchaudio.functional")

    def _hz_to_mel(f, mel_scale="htk"):
        f = torch.as_tensor(f, dtype=torch.float64)
        return 2595.0 * torch.log10(1.0 + f / 700.0)

    def _mel_to_hz(m, mel_scale="htk"):
        m = torch.as_tensor(m, dtype=torch.float64)
        return 700.0 * (10.0 ** (m / 2595.0) - 1.0)

    def _resample(w, orig_freq, new_freq, **kw):
        return Resample(orig_freq, new_freq)(w)

    fun._hz_to_mel = _hz_to_mel
    fun._mel_to_hz = _mel_to_hz
    fun.resample = _resample
    fun.functional = fun          # vocos 走的是 torchaudio.functional.functional
    fun.__path__ = []             # 当包用，才能继续往下 import 子模块
    ta.functional = fun
    ta.__version__ = "stub"
    # transformers 会拿 find_spec 探 torchaudio，没有 __spec__ 会直接抛 ValueError
    try:
        import importlib.machinery
        spec = importlib.machinery.ModuleSpec("torchaudio", loader=None)
        spec.origin = "stub"
        ta.__spec__ = spec
        fun.__spec__ = importlib.machinery.ModuleSpec("torchaudio.functional", loader=None)
    except Exception:
        pass
    sys.modules["torchaudio"] = ta
    sys.modules["torchaudio.functional"] = fun
    sys.modules["torchaudio.functional.functional"] = fun
    print("[克隆] 用内置音频读取替代 torchaudio", flush=True)


def load(ref=None, ref_text=None):
    _stub_torchaudio()
    from f5_tts.api import F5TTS

    if _state["api"] is not None:
        return _state["api"]
    print("[克隆] 加载 F5-TTS …", flush=True)
    api = F5TTS(model="F5TTS_v1_Base", device="cuda")
    _state["api"] = api
    if ref:
        _state["ref"] = str(ref)
    if ref_text is not None:
        _state["ref_text"] = ref_text
    print("[克隆] 就绪", flush=True)
    return api


def _trim_ref(path, max_sec=12.0, keep_all=False):
    """把参考音修成"能用的那一小段"。

    真机上见到的坑：音色文件是一整段录音，前面有几十秒的空白/环境噪音，
    F5 会把这堆静音当成"音色"，结果就是又慢、又念得走音。
    做法：按 30ms 一帧算能量，找到第一声和最后一声，从第一声开始取 max_sec 秒，
    结果缓存到 voice_out/ 下（同一个文件不重复裁）。

    keep_all=True（给了参考文本时）：只掐掉首尾静音，不再截断——
    音频被截短而参考文本还是全文，F5 会把字和声音对错位，克隆立刻走音。"""
    import hashlib

    import numpy as np
    import soundfile as sf

    p = Path(path)
    try:
        st = p.stat()
    except Exception:
        return str(p)
    key = hashlib.md5(("%s|%d|%d|%s" % (p, st.st_mtime, st.st_size, keep_all)).encode()).hexdigest()[:12]
    cache = OUT_DIR / ("ref_%s.wav" % key)
    if cache.exists():
        return str(cache)

    d, sr = sf.read(str(p), dtype="float32", always_2d=True)
    mono = d.mean(axis=1)
    if sr <= 0 or mono.size == 0:
        return str(p)
    hop = max(1, int(sr * 0.03))                    # 30ms 一帧
    n = mono.size // hop
    if n < 4:
        return str(p)
    rms = np.sqrt(np.mean(mono[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    peak = float(rms.max())
    if peak <= 1e-5:                                # 整段都是静音
        return str(p)
    thr = max(peak * 0.06, 10 ** (-42 / 20.0))       # 峰值 6% 或 -42dB，取高的
    voiced = np.where(rms > thr)[0]
    if voiced.size == 0:
        return str(p)
    a = max(0, int(voiced[0] * hop) - int(sr * 0.12))        # 第一声（前面留 0.12 秒气口）
    if keep_all:
        b = min(mono.size, int((voiced[-1] + 1) * hop) + int(sr * 0.15))   # 只去首尾静音
    else:
        b = int(min(mono.size, a + max_sec * sr))            # 只取开头 max_sec 秒
    seg = mono[a:b]
    if seg.size < sr * 0.5:                          # 太短就整段用
        return str(p)
    sf.write(str(cache), seg, sr)
    return str(cache)


def synth(text, ref=None, ref_text=None, out=None):
    import soundfile as sf

    api = load()
    if ref:
        _state["ref"] = str(ref)
    ref = ref or _state["ref"]
    if ref_text:
        _state["ref_text"] = ref_text
    ref_text = ref_text if ref_text is not None else _state["ref_text"]
    if not ref or not Path(ref).exists():
        raise RuntimeError("没有参考音（先在桌宠里攒够样本并生成）")
    try:
        ref = _trim_ref(ref, keep_all=bool((ref_text or "").strip()))
    except Exception:
        pass
    out = Path(out or (OUT_DIR / f"clone_{int(time.time()*1000)}.wav"))
    # 质量参数：步数越多越像、也越慢；cfg 越大越贴参考音色
    try:
        nfe = int(os.environ.get("PET_CLONE_NFE", "48"))
    except Exception:
        nfe = 48
    try:
        cfg = float(os.environ.get("PET_CLONE_CFG", "2.0"))
    except Exception:
        cfg = 2.0
    with _state["lock"]:
        try:
            wav, sr, _ = api.infer(
                ref_file=str(ref),
                ref_text=(ref_text or "").strip(),
                gen_text=text,
                nfe_step=nfe,
                cfg_strength=cfg,
                sway_sampling_coef=-1.0,
                show_info=lambda *a, **k: None,
            )
        except TypeError:          # 老版本 infer 没这些参数
            wav, sr, _ = api.infer(
                ref_file=str(ref),
                ref_text=(ref_text or "").strip(),
                gen_text=text,
                show_info=lambda *a, **k: None,
            )
    sf.write(str(out), wav, sr)
    return str(out)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/health"):
            self._json(200, {"ok": _state["api"] is not None,
                             "ref": bool(_state["ref"]),
                             "ref_text": _state["ref_text"][:20]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception as e:
            self._json(400, {"error": f"bad json: {e}"})
            return
        text = str(data.get("text") or "").strip()
        if not text:
            self._json(400, {"error": "text 不能为空"})
            return
        try:
            t0 = time.time()
            path = synth(text, data.get("ref"), data.get("ref_text"), data.get("out"))
            print(f"[克隆] {time.time()-t0:.1f}s {text[:24]!r} -> {path}", flush=True)
            self._json(200, {"ok": True, "path": path})
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._json(500, {"error": str(e)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true", help="常驻服务模式")
    ap.add_argument("--port", type=int, default=11435)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ref", default=str(BASE / "voice_samples" / "master_ref.wav"))
    ap.add_argument("--ref-text", default=None)
    ap.add_argument("--text", default=None, help="一次性合成这句话")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    ref_text = a.ref_text
    if ref_text is None:
        meta = BASE / "voice_samples" / "master_ref.txt"
        ref_text = meta.read_text(encoding="utf-8").strip() if meta.exists() else ""

    if a.text and not a.serve:
        print(synth(a.text, a.ref, ref_text, a.out))
        return

    load(a.ref if Path(a.ref).exists() else None, ref_text)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"[克隆] 监听 http://{a.host}:{a.port}  参考音 {a.ref}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
