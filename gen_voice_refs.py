"""把 5 个官方音色"搬"到本地：每个音色先联网合成一段干净参考音，
之后断网也能用本机克隆引擎（F5-TTS）按这个音色念任意文字。

用法：
  .\\.venv\\Scripts\\python.exe gen_voice_refs.py           # 只补缺的
  .\\.venv\\Scripts\\python.exe gen_voice_refs.py --force   # 全部重录
"""
import asyncio
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
OUT = BASE / "voice_local"

VOICES = {
    "zh-CN-XiaoxiaoNeural": "晓晓",
    "zh-CN-YunxiNeural": "云希",
    "zh-CN-XiaoyiNeural": "晓伊",
    "zh-CN-YunjianNeural": "云健",
    "zh-CN-liaoning-XiaobeiNeural": "辽宁小北",
}

# 参考稿：常用音素都覆盖，正常语速约 12 秒，念完刚好是 F5 最吃的长度
SCRIPT = ("你好呀，我是MOCO，住在你的电脑桌面上。今天风不大，天气正好，"
          "坐下来慢慢聊两句吧。刚才我把窗子推开，树叶沙沙地响，"
          "桌上的键盘还热着，我一直在听你说话。")


def edge_mp3(text, voice, dst):
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(text, voice, rate="+0%")
        await asyncio.wait_for(comm.save(str(dst)), timeout=40)

    asyncio.run(go())
    return dst.exists() and dst.stat().st_size > 3000


def to_wav(src, dst):
    ff = ["ffmpeg", "-y", "-i", str(src), "-ar", "24000", "-ac", "1",
          "-c:a", "pcm_s16le", str(dst)]
    r = subprocess.run(ff, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    return r.returncode == 0 and dst.exists()


def trim_norm(wav_path, dst, pad=0.12):
    """去首尾静音 + 峰值归一化到 -3dBFS，存 24k 单声道"""
    with wave.open(str(wav_path), "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if a.size == 0:
        return False
    hop = max(1, int(sr * 0.02))
    n = a.size // hop
    rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    thr = max(float(rms.max()) * 0.05, 10 ** (-45 / 20.0))
    voiced = np.where(rms > thr)[0]
    if voiced.size == 0:
        return False
    i0 = max(0, int(voiced[0] * hop - pad * sr))
    i1 = min(a.size, int((voiced[-1] + 1) * hop + pad * sr))
    seg = a[i0:i1].copy()
    peak = float(np.max(np.abs(seg))) or 1.0
    seg = seg * (10 ** (-3 / 20.0) / peak)
    fade = min(int(sr * 0.02), seg.size // 4)
    if fade > 1:
        seg[:fade] *= np.linspace(0, 1, fade)
        seg[-fade:] *= np.linspace(1, 0, fade)
    pcm = (np.clip(seg, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return True


def main():
    force = "--force" in sys.argv
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.gettempdir())
    ok_n = 0
    for voice, cn in VOICES.items():
        d = OUT / voice
        d.mkdir(parents=True, exist_ok=True)
        ref = d / "ref.wav"
        if ref.exists() and not force and ref.stat().st_size > 20000:
            print("已有，跳过：", cn, voice)
            ok_n += 1
            continue
        mp3 = tmp / ("vref_%s.mp3" % voice)
        raw = tmp / ("vref_%s.wav" % voice)
        try:
            if not edge_mp3(SCRIPT, voice, mp3):
                print("合成失败：", cn, voice)
                continue
            if not to_wav(mp3, raw):
                print("转 wav 失败：", cn, voice)
                continue
            if not trim_norm(raw, ref):
                print("裁剪失败：", cn, voice)
                continue
            (d / "ref.txt").write_text(SCRIPT, encoding="utf-8")
            dur = 0.0
            with wave.open(str(ref), "rb") as w:
                dur = w.getnframes() / float(w.getframerate() or 1)
            print("好了：%s（%s）%.1f 秒 %.0f KB" % (cn, voice, dur, ref.stat().st_size / 1024))
            ok_n += 1
        except Exception as e:
            print("出错：", cn, voice, repr(e))
        finally:
            for f in (mp3, raw):
                try:
                    f.unlink()
                except Exception:
                    pass
    print("完成：%d/%d 个音色在本地" % (ok_n, len(VOICES)))
    return 0 if ok_n else 1


if __name__ == "__main__":
    sys.exit(main())
