import json, time, urllib.request, os

BASE = os.environ.get("QWEN4_BASE_URL", "http://127.0.0.1:8081")
CHARS = int(os.environ.get("QWEN4_LONGTEST_CHARS", "255000"))
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
model = json.load(op.open(BASE + "/v1/models", timeout=5))["data"][0]["id"]
doc_path = os.environ.get("QWEN4_LONGTEST_DOC") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "README.md")
text = open(doc_path, encoding="utf-8").read()
text = (text + "\n\n") * ((CHARS // max(1, len(text))) + 2)
text = text[:CHARS]
prompt = "下面是一段很长的技术文档。先阅读，然后用一句话回答最后的问题。\n\n" + text + "\n\n问题：请用一句话说明这套量化方案的目标是什么。"
q = dict(model=model, messages=[{"role": "user", "content": prompt}], temperature=0, seed=31415,
         max_completion_tokens=64, reasoning_effort="none", stream=True, stream_options=dict(include_usage=True))
req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(q).encode(), headers={"Content-Type": "application/json"})
t0 = time.monotonic(); first = last = None; usage = {}; content = []
with op.open(req, timeout=3600) as r:
    for line in r:
        if not line.startswith(b"data: ") or b"[DONE]" in line:
            continue
        x = json.loads(line[6:]); usage = x.get("usage") or usage
        for c in x.get("choices", []):
            d = c.get("delta", {})
            if d.get("content") or d.get("reasoning_content"):
                last = time.monotonic(); first = first or last
                content.append(d.get("content") or "")
n = usage.get("completion_tokens", 0)
print(json.dumps({"prompt_tokens": usage.get("prompt_tokens"), "tokens": n,
                  "ttft_s": round(first - t0, 3), "total_s": round(time.monotonic() - t0, 3),
                  "prefill_tps": round(usage.get("prompt_tokens", 0) / max(first - t0, 1e-3), 1),
                  "decode_tps": round((n - 1) / max(last - first, 1e-3), 2) if n > 1 else None,
                  "answer": "".join(content)[:200]}, ensure_ascii=False))
