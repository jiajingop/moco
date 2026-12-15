# -*- coding: utf-8 -*-
"""多线程分段下载器：专治 download.pytorch.org / 镜像单连接 200~500KB/s 的慢。

用法: python dl_whl.py <url> <保存路径> [线程数]
- 16 线程实测量级 2~6 MB/s（单连接 0.2~0.5 MB/s）
- 断点续传：分片进度存在 <文件>.state，杀进程/断网后重跑接着下，不重头来
- 卡死保护：连续 90 秒一点没涨就自己退出（退出码 2），不会僵在那儿像「没反应」
"""
import json
import os
import sys
import threading
import time
import urllib.request

MB = 1048576.0
STALL = 90          # 连续多少秒毫无进展就判死
TRIES = 25          # 单个分片连续失败多少次放弃


def head(url):
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=25) as r:
        return int(r.headers["Content-Length"]), r.headers.get("Accept-Ranges", "")


def main():
    if len(sys.argv) < 3:
        print("用法: python dl_whl.py <url> <保存路径> [线程数]")
        return
    url, out = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else int(os.environ.get("MOCO_DL_THREADS", "16"))
    try:
        total, ranges = head(url)
    except Exception as e:
        print("连不上这个源：%s: %s" % (type(e).__name__, e), flush=True)
        sys.exit(3)
    if total <= 0:
        print("源没给文件大小，没法分段下", flush=True)
        sys.exit(3)
    print("总大小 %.1f MB　Accept-Ranges=%s　线程=%d" % (total / MB, ranges, n), flush=True)

    part = out + ".part"
    statef = out + ".state"

    if os.path.exists(out) and os.path.getsize(out) == total:
        print("已存在完整文件，跳过", flush=True)
        return
    if os.path.exists(part) and os.path.getsize(part) == total and not os.path.exists(statef):
        os.remove(part)

    chunk = total // n + 1
    state = {}
    if os.path.exists(part) and os.path.getsize(part) == total and os.path.exists(statef):
        try:
            state = {int(k): int(v) for k, v in json.load(open(statef)).items()}
        except Exception:
            state = {}
        print("发现续传点：已完成 %.1f MB" % (sum(state.values()) / MB), flush=True)
    else:
        with open(part, "wb") as f:
            f.truncate(total)
        state = {}

    lock = threading.Lock()
    prog = {"done": sum(state.values())}
    beat = {"t": time.time()}
    fail = {"n": 0}

    def save_state():
        with lock:
            tmp = dict(state)
        try:
            json.dump(tmp, open(statef, "w"))
        except Exception:
            pass

    def worker(i):
        start = i * chunk
        end = min(start + chunk - 1, total - 1)
        if start > end:
            return
        pos = max(start, min(int(state.get(i, start)), end + 1))
        bad = 0
        while pos <= end:
            if fail["n"] >= TRIES * 2:
                return
            try:
                stop = min(pos + 2 * 1048576 - 1, end)
                req = urllib.request.Request(url, headers={"Range": "bytes=%d-%d" % (pos, stop)})
                with urllib.request.urlopen(req, timeout=40) as r:
                    data = r.read()
                if not data:
                    raise IOError("空包")
                with open(part, "r+b") as f:
                    f.seek(pos)
                    f.write(data)
                pos += len(data)
                bad = 0
                with lock:
                    prog["done"] += len(data)
                    state[i] = pos
                    beat["t"] = time.time()
            except Exception:
                bad += 1
                fail["n"] += 1
                if bad >= TRIES:
                    return
                time.sleep(min(1.0 + bad * 0.5, 6.0))

    ths = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(n)]
    t0 = time.time()
    for t in ths:
        t.start()
    while any(t.is_alive() for t in ths):
        time.sleep(3)
        save_state()
        with lock:
            d = prog["done"]
        sp = d / 1024.0 / max(1e-6, time.time() - t0)
        print("  %5.1f%%　%.1f/%.1f MB　%.0f KB/s" % (d * 100.0 / total, d / MB, total / MB, sp), flush=True)
        if time.time() - beat["t"] > STALL:
            print("卡住 %.0f 秒一点没涨，放弃这个源（已下部分保留，换源重跑会接着下）" % STALL, flush=True)
            break
    save_state()
    with lock:
        d = prog["done"]
    if d >= total:
        try:
            os.replace(part, out)
            if os.path.exists(statef):
                os.remove(statef)
        except Exception:
            pass
        print("完成 %.1f MB，平均 %.0f KB/s，用时 %.0f 秒" % (d / MB, d / 1024.0 / max(1e-6, time.time() - t0), time.time() - t0), flush=True)
    else:
        print("未下完（%.1f/%.1f MB），.part 与 .state 保留，换源或重跑会接着下" % (d / MB, total / MB), flush=True)
        sys.exit(2)


main()
