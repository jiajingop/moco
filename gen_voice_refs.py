"""把官方音色（五种语言）"搬"到本地：每个音色先联网合成一段干净参考音，
之后断网也能用本机克隆引擎（F5-TTS）按这个音色念同一语言的任意文字。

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

# 参考稿：每种语言各写一段，覆盖常用音素，正常语速十秒出头，正好是 F5 最吃的长度
SCRIPTS = {
    "zh": ("你好呀，我是MOCO，住在你的电脑桌面上。今天风不大，天气正好，"
           "坐下来慢慢聊两句吧。刚才我把窗子推开，树叶沙沙地响，"
           "桌上的键盘还热着，我一直在听你说话。"),
    "tw": ("你好呀，我是MOCO，住在你的電腦桌面上。今天風不大，天氣正好，"
           "坐下來慢慢聊兩句吧。剛才我把窗子推開，樹葉沙沙地響，"
           "桌上的鍵盤還熱著，我一直在聽你說話。"),
    "en": ("Hi there, I am MOCO, and I live right here on your desktop. "
           "The wind is calm today and the weather is lovely, so let us sit down "
           "and talk for a little while. I pushed the window open just now, and the "
           "leaves are rustling softly while the keyboard on the desk stays warm."),
    "ja": ("こんにちは、MOCOです。あなたのパソコンの画面の上に住んでいます。"
           "今日は風が弱くて、いい天気ですね。少しだけ座ってお話ししましょう。"
           "さっき窓を開けたら、木の葉がさらさらと鳴っていました。"
           "机の上のキーボードはまだ温かくて、私はずっとあなたの話を聞いています。"),
    "ko": ("안녕하세요, 저는 MOCO예요. 당신의 컴퓨터 화면 위에 살고 있어요. "
           "오늘은 바람이 잔잔하고 날씨가 참 좋네요. 잠깐 앉아서 이야기해요. "
           "방금 창문을 열었더니 나뭇잎이 사르르 소리를 냈어요. "
           "책상 위 키보드는 아직 따뜻하고, 저는 계속 당신 말을 듣고 있어요."),
}

VOICES = {
    # 简中
    "zh-CN-XiaoxiaoNeural": ("zh", "晓晓"),
    "zh-CN-YunxiNeural": ("zh", "云希"),
    "zh-CN-XiaoyiNeural": ("zh", "晓伊"),
    "zh-CN-YunjianNeural": ("zh", "云健"),
    "zh-CN-liaoning-XiaobeiNeural": ("zh", "辽宁小北"),
    # 繁體
    "zh-TW-HsiaoChenNeural": ("tw", "曉臻"),
    "zh-TW-YunJheNeural": ("tw", "雲哲"),
    "zh-TW-HsiaoYuNeural": ("tw", "曉雨"),
    # English
    "en-US-AriaNeural": ("en", "Aria"),
    "en-US-GuyNeural": ("en", "Guy"),
    "en-US-JennyNeural": ("en", "Jenny"),
    "en-GB-RyanNeural": ("en", "Ryan"),
    # 日本語
    "ja-JP-NanamiNeural": ("ja", "七海"),
    "ja-JP-KeitaNeural": ("ja", "圭太"),
    # 한국어
    "ko-KR-SunHiNeural": ("ko", "善熙"),
    "ko-KR-InJoonNeural": ("ko", "仁俊"),
}


def edge_mp3(text, voice, dst):
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(text, voice, rate="+0%")
        await asyncio.wait_for(comm.save(str(dst)), timeout=60)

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
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.gettempdir())
    ok_n = 0
    for voice, (lang, name) in VOICES.items():
        if only and voice not in only:
            continue
        script = SCRIPTS[lang]
        d = OUT / voice
        d.mkdir(parents=True, exist_ok=True)
        ref = d / "ref.wav"
        if ref.exists() and not force and ref.stat().st_size > 20000:
            print("已有，跳过：", name, voice)
            ok_n += 1
            continue
        mp3 = tmp / ("vref_%s.mp3" % voice)
        raw = tmp / ("vref_%s.wav" % voice)
        try:
            if not edge_mp3(script, voice, mp3):
                print("合成失败：", name, voice)
                continue
            if not to_wav(mp3, raw):
                print("转 wav 失败：", name, voice)
                continue
            if not trim_norm(raw, ref):
                print("裁剪失败：", name, voice)
                continue
            (d / "ref.txt").write_text(script, encoding="utf-8")
            with wave.open(str(ref), "rb") as w:
                dur = w.getnframes() / float(w.getframerate() or 1)
            print("好了：%s（%s）%.1f 秒 %.0f KB" % (name, voice, dur, ref.stat().st_size / 1024))
            ok_n += 1
        except Exception as e:
            print("出错：", name, voice, repr(e))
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
