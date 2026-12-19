# -*- coding: utf-8 -*-
"""快速装依赖：先把所有轮子的下载地址解析出来，再 12 线程抢带宽，最后离线装。

用法：
    python fast_install.py <python.exe> <requirements.txt> [每文件线程数] [同时几个文件]

和 pip 自己下的区别：pip 每个包只用一条连接（本机 200~500KB/s），
这里每个文件开 12 条 Range 连接、同时下 4 个文件，实测能到 8 MB/s。
"""
import json, os, subprocess, sys, threading, time, urllib.request

MB = 1048576.0
WHEEL_DIR = r"E:\Comfy-Desktop\gongJu\wheels"
MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"


def log(*a):
    print(*a, flush=True)


def head(url):
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=25) as r:
        return int(r.headers["Content-Length"]), r.headers.get("Accept-Ranges", "")


def resolve(py, req_file):
    rep = os.path.join(WHEEL_DIR, "report.json")
    if os.path.exists(rep):
        os.remove(rep)
    log("① 解析依赖（只取元数据，几秒到几十秒）...")
    cmd = [py, "-m", "pip", "install", "--dry-run", "--no-cache-dir",
           "--report", rep, "-r", req_file, "-i", MIRROR,
           "--find-links", WHEEL_DIR,
           "--timeout", "30", "--retries", "3", "-q"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if p.returncode != 0:
        log("解析失败：", (p.stderr or p.stdout)[-800:])
        sys.exit(1)
    data = json.load(open(rep, encoding="utf-8"))
    out = []
    for it in data.get("install", []):
        u = (it.get("download_info") or {}).get("url")
        name = it["metadata"]["name"]
        ver = it["metadata"]["version"]
        fn = u.rsplit("/", 1)[-1].split("#")[0] if u else ""
        if u:
            out.append((name, ver, u, fn))
    log("   需要下载 %d 个包" % len(out))
    return out


def fetch(url, path, threads=12):
    total, ranges = head(url)
    part = path + ".part"
    chunk = total // threads + 1
    if os.path.exists(path) and os.path.getsize(path) == total:
        return True
    with open(part, "wb") as f:
        f.truncate(total)
    done = [0]
    lock = threading.Lock()
    bad = [0]

    def worker(i):
        start, end = i * chunk, min(i * chunk + chunk - 1, total - 1)
        if start > end:
            return
        pos = start
        while pos <= end:
            try:
                req = urllib.request.Request(url, headers={"Range": "bytes=%d-%d" % (pos, min(pos + 2 * MB_ - 1, end))})
                with urllib.request.urlopen(req, timeout=40) as r:
                    data = r.read()
                if not data:
                    raise IOError("空包")
                with open(part, "r+b") as f:
                    f.seek(pos); f.write(data)
                pos += len(data)
                with lock:
                    done[0] += len(data)
            except Exception:
                with lock:
                    bad[0] += 1
                if bad[0] > 60:
                    return
                time.sleep(1.0)

    MB_ = 1048576
    ths = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(threads)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    if done[0] >= total:
        os.replace(part, path)
        return True
    log("   ! %s 只下到 %.1f/%.1f MB" % (os.path.basename(path), done[0] / MB, total / MB))
    return False


def main():
    py = sys.argv[1]
    req_file = sys.argv[2]
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    conc = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    os.makedirs(WHEEL_DIR, exist_ok=True)
    items = resolve(py, req_file)
    # 大文件先下（越大的越先抢带宽）
    sized = []
    for name, ver, url, fn in items:
        try:
            n, _ = head(url)
        except Exception:
            n = 0
        sized.append((n, name, ver, url, fn))
    sized.sort(reverse=True)
    total_bytes = sum(s[0] for s in sized)
    log("② 合计 %.0f MB，%d 线程/文件、同时 %d 个文件" % (total_bytes / MB, per, conc))
    t0 = time.time()
    idx = [0]
    lock = threading.Lock()

    def runner():
        while True:
            with lock:
                if idx[0] >= len(sized):
                    return
                n, name, ver, url, fn = sized[idx[0]]
                idx[0] += 1
            if n == 0:
                continue
            path = os.path.join(WHEEL_DIR, fn)
            if os.path.exists(path) and os.path.getsize(path) == n:
                log("   = %s 已有" % name)
                continue
            ok = fetch(url, path, per if n > 20 * 1048576 else 4)
            log("   %s %s %s (%.1f MB)" % ("✓" if ok else "×", name, ver, n / MB))

    ths = [threading.Thread(target=runner, daemon=True) for _ in range(conc)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    got = sum(os.path.getsize(os.path.join(WHEEL_DIR, f)) for _, _, _, f in [(a, b, c, e) for _, a, b, c, e in sized] if os.path.exists(os.path.join(WHEEL_DIR, f)))
    log("③ 轮子到手 %.0f MB，用时 %.0f 秒（平均 %.1f MB/s）" % (got / MB, time.time() - t0, got / MB / max(1, time.time() - t0)))

    log("④ 离线安装（不联网、不重新下载）...")
    if os.environ.get("FAST_DL_ONLY") == "1":
        log("   （FAST_DL_ONLY=1，只下不装，轮子已存好）")
        return
    cmd = [py, "-m", "pip", "install", "--no-index", "--find-links", WHEEL_DIR,
           "-r", req_file, "--no-warn-script-location"]
    p = subprocess.run(cmd, text=True, encoding="utf-8", errors="ignore")
    log("⑤ pip 退出码 %d" % p.returncode)


main()
