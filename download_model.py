# -*- coding: utf-8 -*-
"""下载本地聊天模型到 models/<名字> 目录（走 hf-mirror 国内镜像，断了重跑会接着下）。

用法：
    python download_model.py            # 默认 qwen（Qwen2.5-1.5B-Instruct，约 3GB）
    python download_model.py qwen       # Qwen2.5-1.5B-Instruct      约 3GB
    python download_model.py 1.5b       # DeepSeek-R1-Distill-Qwen-1.5B 约 3GB
    python download_model.py 3b         # Qwen2.5-3B-Instruct       约 7GB
    python download_model.py 7b         # DeepSeek-R1-Distill-Qwen-7B  约 15GB（8G 显存要靠内存卸载，很慢）
    python download_model.py 14b        # Qwen2.5-14B-Instruct      约 28GB（5090/24G 可用，bf16 直跑）
    python download_model.py ds14b      # DeepSeek-R1-Distill-Qwen-14B 约 28GB
    python download_model.py Qwen/Qwen2.5-1.5B-Instruct    # 也可以直接给仓库名
    python download_model.py whisper    # faster-whisper-small 语音识别权重 -> models/whisper
"""
import os
import sys

MODELS = {
    "qwen": "Qwen/Qwen2.5-1.5B-Instruct",
    "1.5b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
    "ds": "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
    "3b": "Qwen/Qwen2.5-3B-Instruct",
    "7b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
    "14b": "Qwen/Qwen2.5-14B-Instruct",
    "ds14b": "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B",
    "whisper": "Systran/faster-whisper-small",
}

# 语音识别权重固定放 models/whisper（程序就是按这个目录找的）
DIRNAME = {"whisper": "whisper"}

BASE = os.path.dirname(os.path.abspath(__file__))


def main():
    key = (sys.argv[1] if len(sys.argv) > 1 else "qwen").lower()
    repo = MODELS.get(key, sys.argv[1] if len(sys.argv) > 1 else MODELS["qwen"])
    dname = DIRNAME.get(key) or os.path.basename(repo)
    target = os.path.join(BASE, "models", dname)

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "0")

    from huggingface_hub import snapshot_download

    print(f"下载 {repo} -> {target}")
    print(f"镜像 {os.environ['HF_ENDPOINT']}")
    snapshot_download(
        repo_id=repo,
        local_dir=target,
        ignore_patterns=["*.gguf", "*.pth", "pytorch_model*.bin", "*.onnx", "original/*"],
        max_workers=4,
    )
    print("完成：", target)


if __name__ == "__main__":
    main()
