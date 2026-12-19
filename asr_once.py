# -*- coding: utf-8 -*-
"""听写一小段音频，只输出一行 JSON。

给「全功能版 exe」用：exe 里没打包 faster-whisper（那样会多几百 M），
主程序识别时改成调用这个脚本，用安装时装好的 engine 环境来跑。

用法：
    engine\\Scripts\\python.exe asr_once.py 录音.wav [zh] [--out 结果.json]
输出：
    {"text": "听出来的话"}
    {"error": "为什么没听出来"}
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))


def _out_file():
    """--out <路径>：把结果另写一份 UTF-8 文件。
    管道里的 stdout 编码在便携 python 上说不准（cp936/utf-8 都可能），
    走文件就彻底躲开编码问题。"""
    try:
        if "--out" in sys.argv:
            return sys.argv[sys.argv.index("--out") + 1]
    except Exception:
        pass
    return ""


def say(obj):
    line = json.dumps(obj, ensure_ascii=False)
    p = _out_file()
    if p:
        try:
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(line + "\n")
        except Exception:
            pass
    try:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
    except Exception:
        pass
    sys.exit(0)


def main():
    wav = sys.argv[1] if len(sys.argv) > 1 else ""
    lang = (sys.argv[2] if len(sys.argv) > 2 else "zh").lower()
    code = "zh" if lang.startswith("zh") else "en"
    prompt = "以下是普通话的句子，请用简体中文。" if code == "zh" else None

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    if not wav or not os.path.exists(wav):
        say({"error": "没有音频文件：%s" % wav})

    try:
        from faster_whisper import WhisperModel
    except Exception as e:
        say({"error": "engine 里没有 faster-whisper：%s" % str(e)[:80]})

    root = os.path.join(BASE, "models", "whisper")
    os.makedirs(root, exist_ok=True)

    def run(device, compute_type):
        m = WhisperModel("small", device=device, compute_type=compute_type, download_root=root)
        segs, _info = m.transcribe(wav, language=code, vad_filter=True, beam_size=1,
                                   initial_prompt=prompt)
        return "".join(s.text for s in segs).strip()

    last = ""
    for dev, ct in (("cuda", "float16"), ("cpu", "int8")):
        try:
            txt = run(dev, ct)
            say({"text": txt, "device": dev})
        except Exception as e:
            last = "%s/%s 失败：%s" % (dev, ct, str(e)[:100])
    say({"error": last or "识别失败"})


if __name__ == "__main__":
    main()
