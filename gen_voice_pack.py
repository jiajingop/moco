# -*- coding: utf-8 -*-
"""把 5 个官方音色的常用句预录到本地 voice_pack/，没网也能出声。

用法：
    python gen_voice_pack.py            # 只补缺的
    python gen_voice_pack.py --force    # 全部重录
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pet

VOICES = [
    ("晓晓", "zh-CN-XiaoxiaoNeural"),
    ("云希", "zh-CN-YunxiNeural"),
    ("晓伊", "zh-CN-XiaoyiNeural"),
    ("云健", "zh-CN-YunjianNeural"),
    ("辽宁小北", "zh-CN-liaoning-XiaobeiNeural"),
]

LINES = [
    "我在呢",
    "我在",
    "好的",
    "好呀",
    "嗯嗯",
    "知道啦",
    "收到",
    "我在这儿呢",
    "现在没网，云端用不了",
    "网络断了，先用本地的",
    "网连上了，可以用云端了",
    "等我一下",
    "马上就好",
    "让我想想",
    "这句我没听懂",
    "我是MOCO，你的桌面搭子",
    "今天过得怎么样",
    "早点休息吧",
    "记得喝水",
    "声音换好啦",
    "太长了，剩下的写在聊天窗里",
    "克隆引擎没开，我先用官方音色顶着",
    "引擎装好了，可以复制声音了",
    "你的声音样本够了，能用我的声音说话",
    "挡住你了，我挪开",
    "我把窗口放大一点",
    "晚安",
    "再见",
]

FORCE = "--force" in sys.argv
RATE = "+8%"


def job(vid, name, line):
    d = pet.V_PACK / vid
    d.mkdir(parents=True, exist_ok=True)
    f = d / (pet._pack_key(line) + ".mp3")
    if not FORCE and f.exists() and f.stat().st_size > 1200:
        return name, line, "skip"
    ok = False
    for _ in range(3):
        try:
            if pet.edge_tts_save(line, vid, RATE, f, timeout=20):
                ok = True
                break
        except Exception:
            pass
        time.sleep(0.8)
    return name, line, "ok" if ok else "fail"


def main():
    t0 = time.time()
    tasks = [(vid, name, line) for name, vid in VOICES for line in LINES]
    stat = {"ok": 0, "skip": 0, "fail": 0}
    index = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for name, line, r in ex.map(lambda a: job(*a), tasks):
            stat[r] += 1
            if r != "fail":
                index.setdefault(name, {})[line] = pet._pack_key(line) + ".mp3"
    (pet.V_PACK / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(f.stat().st_size for f in pet.V_PACK.rglob("*.mp3"))
    print("录好 %d 句，跳过 %d，失败 %d；共 %d 个文件 %.1f MB，用时 %.0fs"
          % (stat["ok"], stat["skip"], stat["fail"],
             len(list(pet.V_PACK.rglob("*.mp3"))), total / 1048576, time.time() - t0))


if __name__ == "__main__":
    main()
