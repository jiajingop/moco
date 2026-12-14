# -*- coding: utf-8 -*-
"""桌宠的「本地 AI 大脑」—— 手动启动的小服务

* 用 transformers + torch(CUDA) 在本机加载 DeepSeek-R1 蒸馏模型
* 对外提供两种接口，桌宠填其中一个地址就能用：
    - OpenAI 风格：POST /v1/chat/completions
    - Ollama 风格：POST /api/chat
* 只监听 127.0.0.1，不联网、不上传任何内容

用法（由 启动AI大脑.bat 调起，也可命令行跑）：
    python ai_brain.py                       # 默认 1.5B、端口 11434
    python ai_brain.py --model 7b --port 11435
"""
import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIRS = {
    "qwen": "Qwen2.5-1.5B-Instruct",
    "qwen2.5": "Qwen2.5-1.5B-Instruct",
    "1.5b": "DeepSeek-R1-Distill-Qwen-1.5B",
    "ds": "DeepSeek-R1-Distill-Qwen-1.5B",
    "deepseek": "DeepSeek-R1-Distill-Qwen-1.5B",
    "7b": "DeepSeek-R1-Distill-Qwen-7B",
    "3b": "Qwen2.5-3B-Instruct",
    "qwen3b": "Qwen2.5-3B-Instruct",
    "3": "Qwen2.5-3B-Instruct",
    "14b": "Qwen2.5-14B-Instruct",
    "qwen14b": "Qwen2.5-14B-Instruct",
    "ds14b": "DeepSeek-R1-Distill-Qwen-14B",
    "deepseek14b": "DeepSeek-R1-Distill-Qwen-14B",
}
DEFAULT_MODEL = "qwen"      # 默认用听话、不带思考链的 Qwen2.5-1.5B-Instruct

_state = {
    "model": None,
    "tok": None,
    "lock": threading.Lock(),
    "name": "deepseek-r1-local",
    "device": "cpu",
    "loaded_at": 0.0,
}

THINK_RE = re.compile(
    r"<thought>.*?</thought>"
    r"|.*?</think\s*>"
    r"|.*?</thinking>"
    r"|.*?<｜end▁of▁thinking｜>", re.S)
# R1 蒸馏模型的输出形如「思考过程 + 收尾标记 + 答案」，只留后半段。
# 不同导出用的收尾标记不一样，这里把常见的全认上：
#   </think>  </thinking>  <｜end▁of▁thinking｜>  <｜end▁of▁thinking｜>  <|end_of_thinking|>
_TAIL_RE = re.compile(
    r".*?(?:</think\s*>|</thinking>|<｜end▁of▁thinking｜>|<\|end_of_thinking\|>)", re.S)
# 模型偶尔漏出来的特殊 token（半角/全角竖线都有）
_SPECIAL_RE = re.compile(r"<[|｜][^>]{0,40}?[|｜]>")


def pick_model(arg):
    if arg and os.path.isdir(arg):
        return arg
    key = (arg or "1.5b").lower()
    name = MODEL_DIRS.get(key, key)
    p = os.path.join(BASE, "models", name)
    return p


def load_model(path, device):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"[AI] 加载模型：{path}")
    tok = AutoTokenizer.from_pretrained(path)
    use_cuda = device == "cuda" and torch.cuda.is_available()
    if use_cuda:
        kwargs = {
            "dtype": torch.float16,
            "device_map": "auto",
            # 8G 显存装不下的部分自动甩到内存，7B 也能跑（会慢一些）
            "max_memory": {0: "7GiB", "cpu": "48GiB"},
            "low_cpu_mem_usage": True,
        }
    else:
        kwargs = {"dtype": torch.float32}
    model = AutoModelForCausalLM.from_pretrained(path, **kwargs)
    if not use_cuda:
        model = model.to("cpu")
    model.eval()
    _state.update(model=model, tok=tok, device="cuda" if use_cuda else "cpu", loaded_at=time.time())
    name = os.path.basename(path.rstrip("\\/")).lower()
    _state["name"] = name
    if use_cuda:
        print(f"[AI] 就绪，设备 cuda，模型占显存约 {torch.cuda.memory_allocated()/2**30:.2f} GB")
    else:
        print("[AI] 就绪（CPU 模式，会比较慢）")
    _warmup()
    return model, tok


def _warmup():
    """先跑一次短的，把 CUDA kernel 预编译掉，免得第一句等太久"""
    try:
        say([{"role": "user", "content": "你好"}], max_new_tokens=8, temperature=0.3)
        print("[AI] 预热完成")
    except Exception as e:
        print("[AI] 预热失败（不影响使用）：", e)


def _strip(text):
    t = THINK_RE.sub("", text or "")
    t = _SPECIAL_RE.sub("", t)                      # <｜end▁of▁sentence｜> 这类全角 token
    t = t.replace("<|im_end|>", "").replace("<|end▁of▁sentence|>", "").replace("<|endoftext|>", "")
    t = re.sub(r"^[\s\n]+", "", t or "")
    t = t.strip()
    t = re.sub(r"^(好的|嗯|哦)[，,。]?\s*", "", t)
    return t.strip()


def say(messages, max_new_tokens=160, temperature=0.8):
    """messages: [{role, content}] -> 回复文本"""
    import torch

    with _state["lock"]:
        tok, model = _state["tok"], _state["model"]
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        # R1 蒸馏模型默认会先「想一大段」；把思考块当场关掉，它就直接答，快十倍
        if "<think" in prompt[-24:]:
            prompt = prompt.rstrip() + "</think" + ">\n"
        enc = tok(prompt, return_tensors="pt")
        device = "cuda" if _state["device"] == "cuda" else "cpu"
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.inference_mode():
            out = model.generate(
                **enc,
                max_new_tokens=max(24, int(max_new_tokens)),
                do_sample=temperature > 0.05,
                temperature=max(0.05, float(temperature)),
                top_p=0.9,
                repetition_penalty=1.08,
                no_repeat_ngram_size=3,
                pad_token_id=tok.eos_token_id,
            )
        new = out[0][enc["input_ids"].shape[-1]:]
        text = tok.decode(new, skip_special_tokens=True)
    return _strip(text)


def think_then_answer(messages, temperature=0.7, budget=640):
    """让 R1 这类「先想再答」的模型完整想一遍，只把「」后面的答案取出来。
    思考被丢掉，不会念给用户听，但答案比硬关思考靠谱得多。"""
    import torch

    with _state["lock"]:
        tok, model = _state["tok"], _state["model"]
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        enc = tok(prompt, return_tensors="pt")
        device = "cuda" if _state["device"] == "cuda" else "cpu"
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.inference_mode():
            out = model.generate(
                **enc,
                max_new_tokens=int(budget),
                do_sample=temperature > 0.05,
                temperature=max(0.05, float(temperature)),
                top_p=0.9,
                repetition_penalty=1.06,
                pad_token_id=tok.eos_token_id,
            )
        new = out[0][enc["input_ids"].shape[-1]:]
        raw = tok.decode(new, skip_special_tokens=False)
    m = _TAIL_RE.match(raw)
    if m and m.end() < len(raw):
        ans = raw[m.end():]
        # 答案里如果还有闲聊尾巴，按结束符截断，别让语音念太久
        ans = ans.split("<｜end▁of▁sentence｜>")[0].split("<|im_end|>")[0]
        ans = _SPECIAL_RE.sub("", ans)
        ans = _strip(ans)
        if len(ans) >= 2:
            return ans
    return _strip(raw)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):   # 安静一点，只保留错误
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/api/tags", "/v1/models", "/health"):
            if self.path in ("/v1/models", "/api/tags"):
                self._send(200, {"object": "list", "data": [{"id": _state["name"], "object": "model"}]}
                           if self.path == "/v1/models" else
                           {"models": [{"name": _state["name"]}]})
            else:
                self._send(200, {"ok": True, "model": _state["name"], "device": _state["device"]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception as e:
            self._send(400, {"error": f"bad json: {e}"})
            return
        # 换模型：桌宠选中另一个本地模型后调这里，不用重启服务
        if self.path.startswith("/reload") or self.path.startswith("/switch"):
            key = str(data.get("model") or DEFAULT_MODEL)
            try:
                path = pick_model(key)
                if not os.path.isdir(path):
                    self._send(404, {"ok": False, "error": f"没有这个模型目录：{path}"})
                    return
                _state.update(model=None, tok=None)
                import gc
                gc.collect()
                try:
                    import torch
                    torch.cuda.empty_cache()
                except Exception:
                    pass
                load_model(path, _state.get("want_device") or "cuda")
                print(f"[AI] 已切换到 {_state['name']}")
                self._send(200, {"ok": True, "model": _state["name"]})
            except Exception as e:
                import traceback
                traceback.print_exc()
                self._send(500, {"ok": False, "error": str(e)})
            return
        msgs = data.get("messages") or []
        if not msgs:
            self._send(400, {"error": "messages 不能为空"})
            return
        # 只保留 user / assistant / system，别把奇怪字段带进模板
        clean = [{"role": m.get("role", "user"), "content": str(m.get("content", ""))}
                 for m in msgs if m.get("content")]
        mx = data.get("max_tokens") or data.get("options", {}).get("num_predict") or 160
        tp = data.get("temperature", 0.8)
        try:
            t0 = time.time()
            nm = (_state.get("name") or "").lower()
            if "deepseek" in nm or "-r1" in nm or "r1-" in nm:
                reply = think_then_answer(clean, tp, max(320, mx * 4))
            else:
                reply = say(clean, mx, tp)
            dt = time.time() - t0
            print(f"[AI] {dt:.1f}s  {clean[-1]['content'][:40]!r} -> {reply[:60]!r}")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._send(500, {"error": str(e)})
            return
        if self.path.startswith("/api/chat"):
            self._send(200, {"model": _state["name"],
                             "message": {"role": "assistant", "content": reply},
                             "done": True})
        else:
            self._send(200, {"id": "chatcmpl-local", "object": "chat.completion",
                             "model": _state["name"],
                             "choices": [{"index": 0, "finish_reason": "stop",
                                          "message": {"role": "assistant", "content": reply}}]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="qwen（Qwen2.5-1.5B-Instruct，默认）/ ds（DeepSeek-R1-Distill-1.5B）/ 7b / 模型目录")
    ap.add_argument("--port", type=int, default=11434)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    a = ap.parse_args()

    _state["want_device"] = a.device
    path = pick_model(a.model)
    if not os.path.isdir(path) or not os.path.exists(os.path.join(path, "config.json")):
        print(f"[AI] 找不到模型目录：{path}")
        print("[AI] 先双击 下载AI模型.bat 把模型下下来")
        sys.exit(2)

    load_model(path, a.device)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"[AI] 监听 http://{a.host}:{a.port}   浏览器打开可看状态；Ctrl+C 或关窗口即停止")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[AI] 已停止")


if __name__ == "__main__":
    main()
