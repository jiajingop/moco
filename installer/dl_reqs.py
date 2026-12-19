# -*- coding: utf-8 -*-
"""按 requirements 的钉版清单，直接从镜像站抓对应的 whl（不做依赖解析，免冲突）。

用法: python dl_reqs.py <requirements.txt> <输出目录> [线程/文件] [并发文件数]
挑选规则: cp310-win_amd64 优先，其次 py3-none-any / py2.py3-none-any（纯 Python 包）。
"""
import json, os, re, sys, threading, time, urllib.request
from urllib.parse import urljoin

MB = 1048576
INDEX = "https://pypi.tuna.tsinghua.edu.cn/simple"


def head_size(url):
    """HEAD 有些 CDN 不认，改成 Range: 0-0 拿 Content-Range 里的总大小。"""
    try:
        req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            cr = r.headers.get("Content-Range") or ""
            if "/" in cr:
                return int(cr.rsplit("/", 1)[1])
            return int(r.headers.get("Content-Length") or 0)
    except Exception:
        return 0


def simple_json(name):
    url = "%s/%s/" % (INDEX, name)
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.pypi.simple.v1+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pick(name, ver):
    data = simple_json(name)
    files = data.get("files", [])
    cands = []
    for f in files:
        fn = f["filename"]
        if not fn.endswith(".whl"):
            continue
        if f.get("yanked"):
            continue
        low = fn.lower()
        # 版本号得夹在两个分隔符之间，避免 0.7.1 误配 0.7.10
        if not re.search(r"[-_]" + re.escape(ver.lower()) + r"[-_]", low):
            continue
        score = 0
        if "cp310" in low and "win_amd64" in low:
            score = 100
        elif "py3-none-any" in low or "py2.py3-none-any" in low:
            score = 50
        elif "cp310" in low:
            score = 30
        if score == 0:
            continue
        # 镜像返回的是相对路径，得按索引页补全
        cands.append((score, fn, urljoin("%s/%s/" % (INDEX, name), f["url"])))
    if not cands:
        return None
    cands.sort(reverse=True)
    return cands[0][1], cands[0][2]


def fetch(url, path, threads=12):
    total = head_size(url)
    part = path + ".part"
    if os.path.exists(path) and (total == 0 or os.path.getsize(path) == total):
        return True
    if total == 0:
        urllib.request.urlretrieve(url, part)
        os.replace(part, path)
        return True
    chunk = total // threads + 1
    with open(part, "wb") as f:
        f.truncate(total)
    done = [0]
    lock = threading.Lock()

    def worker(i):
        start, end = i * chunk, min(i * chunk + chunk - 1, total - 1)
        if start > end:
            return
        pos = start
        bad = 0
        while pos <= end:
            try:
                req = urllib.request.Request(url, headers={"Range": "bytes=%d-%d" % (pos, min(pos + 2 * MB - 1, end))})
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
                bad += 1
                if bad > 40:
                    return
                time.sleep(1.0)

    ths = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(threads)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    if done[0] >= total:
        os.replace(part, path)
        return True
    return False


def parse(req_file):
    out = []
    for line in open(req_file, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9._\-]+)\s*==\s*([A-Za-z0-9._+\-]+)$", line)
        if not m:
            print("跳过（不是钉版）:", line, flush=True)
            continue
        out.append((m.group(1), m.group(2)))
    return out


def main():
    req_file, outdir = sys.argv[1], sys.argv[2]
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    conc = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    os.makedirs(outdir, exist_ok=True)
    pkgs = parse(req_file)
    print("清单 %d 个包，先查每包该下哪个轮子..." % len(pkgs), flush=True)

    plan, missing = [], []
    for name, ver in pkgs:
        target = os.path.join(outdir, "%s-%s.whl" % (name, ver))
        # 已经有同名 whl（比如 torch 的本地版）就跳过
        hit = [f for f in os.listdir(outdir) if f.lower().startswith(name.lower().replace("-", "_")) and f.endswith(".whl")]
        if name.lower() in ("torch", "torchaudio"):
            plan.append((0, name, ver, None))
            continue
        try:
            got = pick(name, ver)
        except Exception as e:
            missing.append((name, ver, "索引失败 %s" % e))
            continue
        if not got:
            missing.append((name, ver, "镜像里没找到 cp310/纯 Python 轮子"))
            continue
        fn, url = got
        size = head_size(url)
        plan.append((size, name, ver, os.path.join(outdir, fn), url))

    total_bytes = sum(p[0] for p in plan)
    print("待下载 %.0f MB（%d 个），%d 线程/文件、同时 %d 个" % (total_bytes / MB, len(plan), per, conc), flush=True)
    plan.sort(reverse=True, key=lambda x: x[0])
    idx = [0]
    lock = threading.Lock()
    t0 = time.time()

    def runner():
        while True:
            with lock:
                if idx[0] >= len(plan):
                    return
                item = plan[idx[0]]
                idx[0] += 1
            size, name, ver, path = item[0], item[1], item[2], item[3]
            url = item[4] if len(item) > 4 else None
            if url is None:
                continue
            if os.path.exists(path) and os.path.getsize(path) == size:
                print("   = %s %s 已有" % (name, ver), flush=True)
                continue
            ok = fetch(url, path, per if size > 20 * MB else 4)
            print("   %s %s %s %.1fMB" % ("✓" if ok else "×", name, ver, size / MB), flush=True)

    ths = [threading.Thread(target=runner, daemon=True) for _ in range(conc)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    got = sum(f.stat().st_size for f in os.scandir(outdir) if f.name.endswith(".whl"))
    print("完成：%d 个 whl / %.0f MB，用时 %.0f 秒" % (sum(1 for f in os.scandir(outdir) if f.name.endswith('.whl')), got / MB, time.time() - t0), flush=True)
    if missing:
        print("没抓到的 %d 个：" % len(missing), flush=True)
        for n, v, why in missing:
            print("   - %s==%s  %s" % (n, v, why), flush=True)


main()
