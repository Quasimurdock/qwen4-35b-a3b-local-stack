"""Short-task speed bench for a running Qwen4 endpoint (Strata or Basalt, OpenAI API, streaming)."""
import json, statistics, subprocess, sys, threading, time, urllib.request, os

BASE = os.environ.get("QWEN4_BASE_URL", "http://127.0.0.1:8081")
LABEL = sys.argv[1] if len(sys.argv) > 1 else "v4_std_q4k_64k"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT_DIR, exist_ok=True)
OUT = os.path.join(OUT_DIR, f"speed_{LABEL}.jsonl")
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
model = json.load(op.open(BASE + "/v1/models", timeout=5))["data"][0]["id"]
TOOLS = [{"type": "function", "function": {"name": n, "description": d, "parameters": {"type": "object", "properties": p, "required": list(p)}}} for n, d, p in [
    ("get_weather", "Current weather for a city", {"city": {"type": "string"}, "unit": {"type": "string", "enum": ["c", "f"]}}),
    ("get_stock_price", "Latest stock price for a ticker", {"ticker": {"type": "string"}}),
    ("convert_currency", "Convert an amount between currencies", {"amount": {"type": "number"}, "from": {"type": "string"}, "to": {"type": "string"}})]]
SHORT = [
    ("zh_chat", "用中文详细解释 TCP 拥塞控制里慢启动、拥塞避免、快重传和快恢复的过程，并比较 Reno 与 CUBIC 的差异。", "none", 512, None),
    ("code", "Write a complete Python 3.11 implementation of an LRU cache with O(1) get/put, TTL expiry, thread safety, and ten unittest cases. Only code.", "none", 512, None),
    ("thinking", "A bag has 4 red, 5 blue and 6 green balls. Three balls are drawn without replacement. What is the probability that all three colors appear, given that at least one red ball is drawn? Show the exact fraction.", "high", 1536, None),
    ("tool_parallel", "Get the weather in Tokyo, Paris and New York in Celsius, the stock price of NVDA and AAPL, and convert 250 USD to EUR. Call all needed tools at once.", "none", 512, TOOLS),
]

def vram_sampler(stop, peak):
    while not stop.is_set():
        try:
            v = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.split()[0])
            peak[0] = max(peak[0], v)
        except Exception:
            pass
        time.sleep(0.5)

def run(task, messages, effort, max_tok, tools):
    q = dict(model=model, messages=messages, temperature=0, seed=31415, max_completion_tokens=max_tok, reasoning_effort=effort,
             stream=True, stream_options=dict(include_usage=True))
    if tools:
        q["tools"] = tools
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(q).encode(), headers={"Content-Type": "application/json"})
    stop = threading.Event(); peak = [0]; th = threading.Thread(target=vram_sampler, args=(stop, peak), daemon=True); th.start()
    t0 = time.monotonic(); first = last = None; usage = {}; ntool = 0; finish = None
    try:
        with op.open(req, timeout=3600) as r:
            for line in r:
                if not line.startswith(b"data: ") or b"[DONE]" in line:
                    continue
                x = json.loads(line[6:]); usage = x.get("usage") or usage
                for c in x.get("choices", []):
                    d = c.get("delta", {})
                    if d.get("content") or d.get("reasoning_content") or d.get("tool_calls"):
                        last = time.monotonic(); first = first or last
                    for tc in d.get("tool_calls") or []:
                        if tc.get("function", {}).get("name"):
                            ntool += 1
                    finish = c.get("finish_reason") or finish
    finally:
        stop.set(); th.join()
    n = usage.get("completion_tokens", 0)
    row = dict(label=LABEL, task=task, prompt_tokens=usage.get("prompt_tokens"), tokens=n, ttft=round(first - t0, 3),
               prefill_tps=round(usage.get("prompt_tokens", 0) / max(first - t0, 1e-3), 1),
               tok_s=round((n - 1) / max(last - first, 1e-3), 2), finish=finish,
               tool_calls=ntool if tools else None, peak_vram_mib=peak[0])
    print(json.dumps(row, ensure_ascii=False), flush=True)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row

# Warm-up request, discarded.
run("warmup", [{"role": "user", "content": "Reply with the word ready."}], "none", 32, None)

rows = {}
for task, prompt, effort, mt, tools in SHORT:
    rows[task] = [run(task, [{"role": "user", "content": prompt}], effort, mt, tools) for _ in range(3)]
summ = {t: {"median_tok_s": statistics.median(r["tok_s"] for r in v), "median_ttft": statistics.median(r["ttft"] for r in v),
            "prompt_tokens": v[0]["prompt_tokens"], "peak_vram_mib": max(r["peak_vram_mib"] for r in v),
            "tool_calls": v[0]["tool_calls"]} for t, v in rows.items()}
print("SUMMARY", json.dumps(summ, ensure_ascii=False), flush=True)
with open(os.path.join(OUT_DIR, f"summary_{LABEL}.json"), "w", encoding="utf-8") as f:
    json.dump({"label": LABEL, "model": model, "summary": summ}, f, ensure_ascii=False, indent=1)
