"""Contract-accurate fake of the nano-banana gateway, for offline testing.

Serves the same shape the real gateway does so the upload -> quote -> submit ->
poll -> download transport in ``nb_gateway.py`` can be exercised without a key
or a charge:

  POST /v1/files               -> {"id": "file-fake-N"}
  POST /api/media/price        -> {ok, priceRub, chargeBasis, quoteId, expiresAt}
  POST /api/media/generate     -> 202 {ok, jobId, status:"processing"}
  GET  /api/media/jobs/<id>    -> processing once, then success + resultUrls
  GET  /media/<name>           -> image bytes

Set ``FAKE_BAD_FIRST=1`` (default) to serve a deliberately broken raster on the
first job, so the re-prompt/attempt-cap path is exercised too.  Otherwise every
job returns the real gold sheet.  Point the flow at it with:

  IMAGE_MODEL_URL=http://127.0.0.1:8765 IMAGE_MODEL_API_KEY=fake \
  python3 ai_sprite_flow.py generate rebels shooter

Run: ``python3 _fake_provider.py [port]``.
"""
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GOOD = ROOT / "refs" / "rebels" / "shooter_sheet.jpg"
BAD = ROOT / "refs" / "incoming" / "broken_sheet.png"
BAD_FIRST = os.environ.get("FAKE_BAD_FIRST", "1") == "1"

state = {"n": 0, "jobn": 0, "jobs": {}, "polls": {}}
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            import json
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        if length:
            self.rfile.read(length)
        if self.path == "/v1/files":
            with LOCK:
                state["n"] += 1
                n = state["n"]
            return self._send(200, {"id": f"file-fake-{n}"})
        if self.path == "/api/media/price":
            return self._send(200, {
                "ok": True, "priceRub": 1.0, "chargeBasis": "per_image",
                "quoteId": "q-" + uuid.uuid4().hex[:8],
                "expiresAt": "2099-01-01T00:00:00Z"})
        if self.path == "/api/media/generate":
            with LOCK:
                state["jobn"] += 1
                n = state["jobn"]
            job = "job-" + uuid.uuid4().hex[:8]
            state["jobs"][job] = n
            state["polls"][job] = 0
            return self._send(202, {"ok": True, "jobId": job,
                                    "status": "processing"})
        return self._send(404, {"error": "not found"})

    def do_GET(self):
        if self.path.startswith("/v1/model-capabilities/"):
            return self._send(200, {"capabilities": {
                "resolution": ["1K", "2K"], "batch": 1,
                "aspect_ratio": ["1:1"]}})
        if self.path.startswith("/api/media/jobs/"):
            job = self.path.rsplit("/", 1)[-1]
            if job not in state["jobs"]:
                return self._send(404, {"error": "unknown job"})
            state["polls"][job] += 1
            if state["polls"][job] < 2:
                return self._send(200, {"ok": True, "status": "processing"})
            return self._send(200, {
                "ok": True, "status": "success", "cost_rub": 1.0,
                "resultUrls": [f"http://127.0.0.1:{self.server.server_port}"
                               f"/media/{job}.png"]})
        if self.path.startswith("/media/"):
            n = state["jobs"].get(self.path.rsplit("/", 1)[-1][:-4], 1)
            src = BAD if (BAD_FIRST and n == 1 and BAD.is_file()) else GOOD
            return self._send(200, src.read_bytes(), "image/png")
        return self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"fake gateway on http://127.0.0.1:{port}  bad_first={BAD_FIRST}")
    # Threaded so the client's parallel reference uploads are served
    # concurrently, matching the real gateway instead of serialising them.
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
