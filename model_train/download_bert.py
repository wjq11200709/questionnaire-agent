# -*- coding: utf-8 -*-
"""从 hf-mirror 下载 bert-base-chinese 必需文件到本地目录（带重试退避）"""
import os, time, io, sys, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

DEST = r"C:\Users\wjq\WorkBuddy\2026-10-17-12-56-43\model_train\bert-base-chinese"
os.makedirs(DEST, exist_ok=True)
FILES = ["config.json", "tokenizer_config.json", "vocab.txt", "tokenizer.json", "model.safetensors"]
BASE = "https://hf-mirror.com/bert-base-chinese/resolve/main/"

for name in FILES:
    dest = os.path.join(DEST, name)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        # tokenizer_config.json 需要是合法 JSON，跳过时验证一下
        if name.endswith(".json"):
            try:
                import json
                json.load(open(dest, encoding="utf-8"))
                print(f"skip {name} (ok, {os.path.getsize(dest)}B)")
                continue
            except Exception:
                pass
        else:
            print(f"skip {name} (ok, {os.path.getsize(dest)}B)")
            continue
    for attempt in range(8):
        try:
            req = urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if name.endswith(".json") and len(data) < 2:
                raise ValueError("empty json")
            with open(dest, "wb") as f:
                f.write(data)
            print(f"OK {name} {len(data)}B")
            break
        except Exception as e:
            wait = 5 + attempt * 8
            print(f"retry {name} ({attempt+1}/8): {e} -> wait {wait}s", flush=True)
            time.sleep(wait)
    else:
        print(f"FAILED {name}")
        sys.exit(1)
    time.sleep(2)
print("ALL DONE")
