"""Local VisionPsy2-850M backend (llama.cpp llama-server, CPU)."""
import base64, json, os, shutil, subprocess, time, urllib.request, atexit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_REPO = "qvac/VisionPsy2-850M-GGUF"
LM_FILE = os.environ.get("RECEIPTLENS_LM", "VisionPsy2-850M-q8_0.gguf")
MMPROJ_FILE = "mmproj-VisionPsy2-850M-q8.gguf"
LLAMA_TAG = "b11938"
PORT = int(os.environ.get("RECEIPTLENS_PORT", "8091"))
THREADS = os.environ.get("RECEIPTLENS_THREADS", str(os.cpu_count() or 4))


def find_llama_server():
    env = os.environ.get("LLAMA_SERVER")
    if env and os.path.exists(env):
        return env
    cand = os.path.join(ROOT, "tools", f"llama-{LLAMA_TAG}", "llama-server")
    if os.path.exists(cand):
        return cand
    return shutil.which("llama-server")


def _healthy(port=PORT):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


_proc = None


def ensure_server(log=print):
    """Start llama-server if it is not already running on PORT. Returns True if we started it."""
    global _proc
    if _healthy():
        return False
    binary = find_llama_server()
    if not binary:
        raise SystemExit("llama-server not found. Run ./setup.sh first.")
    models = os.environ.get("RECEIPTLENS_MODELS", os.path.join(ROOT, "models"))
    lm, mm = os.path.join(models, LM_FILE), os.path.join(models, MMPROJ_FILE)
    for p in (lm, mm):
        if not os.path.exists(p):
            raise SystemExit(f"missing model file {p}. Run ./setup.sh first.")
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = os.path.dirname(binary) + ":" + env.get("LD_LIBRARY_PATH", "")
    logf = open(os.path.join(ROOT, "tools", "server.log"), "a")
    cmd = [binary, "-m", lm, "--mmproj", mm, "-t", str(THREADS), "-c", "8192",
           "--image-min-tokens", "64", "--image-max-tokens", "16384", "--jinja", "-ngl", "0",
           "--port", str(PORT), "--host", "127.0.0.1"]
    log(f"[model] starting llama-server ({os.path.basename(lm)}) on 127.0.0.1:{PORT}")
    _proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env=env)
    atexit.register(stop_server)
    for _ in range(180):
        if _healthy():
            return True
        if _proc.poll() is not None:
            raise SystemExit("llama-server exited; see tools/server.log")
        time.sleep(1)
    raise SystemExit("llama-server did not become healthy")


def stop_server():
    global _proc
    if _proc and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(10)
        except Exception:
            _proc.kill()
    _proc = None


def ask(image_path, prompt, max_tokens=700, timeout=900):
    """Send image + prompt (image first, greedy decoding, thinking off via --jinja template default)."""
    with open(image_path, "rb") as f:
        raw = f.read()
    mime = "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"
    url = f"data:{mime};base64," + base64.b64encode(raw).decode()
    body = {"temperature": 0, "max_tokens": max_tokens, "cache_prompt": True,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": url}},
                {"type": "text", "text": prompt}]}]}
    t = time.time()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        j = json.load(r)
    text = j["choices"][0]["message"]["content"]
    # strip an empty thinking block if the template emits one
    if "</think>" in text:
        text = text.split("</think>", 1)[1]
    return text.strip(), round(time.time() - t, 2), j.get("usage", {})
