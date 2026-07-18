"""One-off verification: run the real app under `uvicorn` as a subprocess
(matching actual deployment) and drive it over real HTTP, with a tiny fake
LLM backend standing in for openai_compatible. Confirms the subprocess-based
executor works when `app/main.py` is *imported* (as in real deployment),
not run as __main__ (which is a known, unrelated multiprocessing/Windows
gotcha for ad-hoc scripts -- see the RuntimeError this script exists to
rule out).
"""
from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

GOOD_CODE = (
    "```python\n"
    "grouped = df.groupby('region', as_index=False)['amount'].sum()\n"
    "fig = px.bar(grouped, x='region', y='amount')\n"
    "```"
)


class FakeLLMHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        body = json.dumps(
            {"choices": [{"message": {"content": GOOD_CODE}}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002 - silence default logging
        pass


def wait_for(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.3)
    return False


def main() -> int:
    fake_llm = http.server.HTTPServer(("127.0.0.1", 0), FakeLLMHandler)
    fake_llm_port = fake_llm.server_port
    threading.Thread(target=fake_llm.serve_forever, daemon=True).start()

    env = os.environ.copy()
    env["LLM_PROVIDER"] = "openai_compatible"
    env["LLM_API_KEY"] = "test-key"
    env["LLM_MODEL"] = "test-model"
    env["LLM_BASE_URL"] = f"http://127.0.0.1:{fake_llm_port}"

    uvicorn_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8099"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        if not wait_for("http://127.0.0.1:8099/api/health"):
            print("uvicorn never came up. Output so far:")
            print(uvicorn_proc.stdout.read())
            return 1

        with open("data/sample.xlsx", "rb") as f:
            content = f.read()
        boundary = "----boundary"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="sample.xlsx"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            "http://127.0.0.1:8099/api/upload",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        upload_resp = json.loads(urllib.request.urlopen(req, timeout=15).read())
        session_id = upload_resp["session_id"]
        print("upload ok, session_id:", session_id)

        gen_req = urllib.request.Request(
            "http://127.0.0.1:8099/api/generate",
            data=json.dumps(
                {"session_id": session_id, "prompt": "amount by region", "active_sheet": "sales"}
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        raw = urllib.request.urlopen(gen_req, timeout=30).read().decode()
        events = [json.loads(line) for line in raw.splitlines() if line.strip()]
        types = [e["type"] for e in events]
        print("event types:", types)

        assert "result" in types, f"no result event; full stream: {events}"
        result_event = events[types.index("result")]
        assert result_event["format"] == "plotly", result_event
        assert types[-1] == "done"
        print("E2E_UVICORN_OK: real uvicorn deployment + subprocess executor works end-to-end")
        return 0
    finally:
        uvicorn_proc.terminate()
        try:
            uvicorn_proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            uvicorn_proc.kill()
        fake_llm.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
