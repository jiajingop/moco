# -*- coding: utf-8 -*-
"""把开源目录打成三个 zip：全量源码包 / 网页上传版 / 网页上传版(英文文件名)。

用法：
    python pack_zip.py                     # 从默认目录打包到默认输出目录
    python pack_zip.py <src_dir> <out_dir>
"""
import io
import os
import sys
import zipfile

DEFAULT_SRC = r"E:\Comfy-Desktop\gongJu\desktop_pet\_pkg\MOCO-Desktop-Pet"
DEFAULT_OUT = r"E:\Comfy-Desktop\gongJu"

# 顶层目录里这些永远不进包
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "models", "dist_exe",
             "voice", "voice_out", "voices", "voice_samples", "保存"}
# 这些文件永远不进包
SKIP_FILES = {"config_girl.json", ".pet_girl.lock", "package-lock.json"}

# 网页版（不含安装包）额外排除
SKIP_WEB = {"release"}

# 语音包目录：源码包里原样带；网页包里折成 voice_offline.zip
BUNDLE_DIRS = {"voice_pack", "voice_local"}

# 英文文件名映射
EN_NAME = {
    "USER_GUIDE_zh.md": "USER_GUIDE_zh.md",
    "USER_GUIDE_zh-Hant.md": "USER_GUIDE_zh-Hant.md",
    "install.bat": "install.bat",
    "install_deps.bat": "install_deps.bat",
    "run.bat": "run.bat",
}
# 文档里对这些文件名的引用同步替换
EN_REF = {
    "USER_GUIDE_zh.md": "USER_GUIDE_zh.md",
    "USER_GUIDE_zh-Hant.md": "USER_GUIDE_zh-Hant.md",
    "install.bat": "install.bat",
    "install_deps.bat": "install_deps.bat",
    "run.bat": "run.bat",
}

TEXT_EXT = {".md", ".txt", ".html", ".bat", ".py", ".json", ".iss", ".gitignore", ""}


def collect(src, with_release):
    drops = set(SKIP_DIRS) | (set() if with_release else set(SKIP_WEB))
    if not with_release:
        drops |= set(BUNDLE_DIRS)      # 网页版把它们折成一个 voice_offline.zip
    items = []
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in drops]
        for f in files:
            if f in SKIP_FILES:
                continue
            full = os.path.join(root, f)
            rel = os.path.relpath(full, src).replace("\\", "/")
            if not with_release and rel.startswith("release/"):
                continue
            items.append((full, rel))
    items.sort(key=lambda x: x[1].lower())
    return items


def translate(rel, raw):
    ext = os.path.splitext(rel)[1].lower()
    if ext not in TEXT_EXT:
        return raw
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw
    for zh, en in EN_REF.items():
        s = s.replace(zh, en)
    return s.encode("utf-8")


def build(src, out, zpath, with_release, english):
    items = collect(src, with_release)
    total = 0
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for full, rel in items:
            name = EN_NAME.get(os.path.basename(rel)) if english else None
            arc = os.path.join(os.path.dirname(rel), name).replace("\\", "/") if name else rel
            with open(full, "rb") as fh:
                raw = fh.read()
            data = translate(rel, raw) if english else raw
            z.writestr(arc, data)
            total += len(data)
        if not with_release:
            data = bundle_voice(src)
            if data:
                z.writestr("voice_offline.zip", data)
                total += len(data)
    size = os.path.getsize(zpath)
    print(f"{os.path.basename(zpath)}: {len(items)} files / {size/1024/1024:.2f} MB "
          f"(raw {total/1024/1024:.2f} MB)")
    return zpath


def bundle_voice(src):
    """把 voice_pack / voice_local 打成一个内嵌 zip，网页版仓库就不会多出 165 个音频文件"""
    pairs = []
    for d in BUNDLE_DIRS:
        root = os.path.join(src, d)
        for r, _, fs in os.walk(root):
            for f in fs:
                full = os.path.join(r, f)
                pairs.append((full, os.path.relpath(full, src).replace("\\", "/")))
    if not pairs:
        return b""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bz:
        for full, rel in sorted(pairs, key=lambda x: x[1].lower()):
            bz.write(full, rel)
    print(f"  + voice_offline.zip: {len(pairs)} files / {buf.tell()/1024/1024:.2f} MB")
    return buf.getvalue()


def check_sensitive(src):
    bad = []
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f in ("config_girl.json",):
                bad.append(os.path.join(root, f))
    return bad


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC
    out = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT
    bad = check_sensitive(src)
    print("敏感文件检查:", bad if bad else "无")
    if bad:
        print("!! 含有配置文件，已中止")
        return 1
    build(src, out, os.path.join(out, "MOCO-Desktop-Pet_v1.1.3_源码.zip"), True, False)
    build(src, out, os.path.join(out, "MOCO_v1.1.3_网页上传版.zip"), False, False)
    build(src, out, os.path.join(out, "MOCO_v1.1.3_网页上传版_英文名.zip"), False, True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
