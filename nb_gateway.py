"""Nano-banana media-gateway client (PlusVibeAPI).

This is the live transport the sprite flow uses to turn a request bundle into a
raster sheet.  It is deliberately small and model-agnostic: the same call shape
works for any ``kind: image`` model on the gateway; only the ``model`` id and a
few ``opts`` change.

Contract (verified against the live gateway docs and
``GET /v1/model-capabilities/<model>``):

  POST /v1/files                 multipart ``file`` + ``purpose`` -> ``{"id":"file-pv-..."}``
  POST /api/media/price          same body as generate -> free quote
                                 ``{ok, priceRub, quoteId, expiresAt, ...}``
  POST /api/media/generate       202 ``{ok, jobId, status:"processing"}``
  GET  /api/media/jobs/{jobId}   poll -> ``{status: processing|success|fail,
                                 resultUrls:[...], cost_rub, ...}``
  GET  resultUrls[0]             the raster bytes (gateway URLs expire in ~5 days)

Top-level request fields are only ``model``, ``prompt``, ``opts``, and the
optional ``strict`` / ``quote_id`` / ``max_price_rub`` / ``webhook_url``.
Everything model-specific (references, aspect, resolution, format) goes inside
``opts``.  Reference images are passed by id via ``opts.input_file_ids`` after
uploading them with the Files API, so the model never needs a public URL.

Nothing here spends money on its own: ``quote()`` is free, and ``generate()``
only submits a job when ``dry_run`` is False *and* a quote was obtained first.
"""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://plusvibeapi.ru"
DEFAULT_MODEL = "nano-banana-2.1"


class GatewayError(RuntimeError):
    """A gateway call failed; the message carries the HTTP status + body."""


def _request(url, *, data=None, headers=None, method="GET", timeout=180):
    req = urllib.request.Request(url, data=data, headers=headers or {},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise GatewayError(f"HTTP {exc.code} {url}: {body[:600]}") from exc
    except urllib.error.URLError as exc:
        raise GatewayError(f"unreachable {url}: {exc.reason}") from exc


def _multipart(fields, files):
    """Encode multipart/form-data.

    ``fields``: {name: str}; ``files``: {name: (filename, bytes, content_type)}.
    """
    boundary = "----nb" + str(int(time.time() * 1000))
    crlf = b"\r\n"
    out = []
    for k, v in fields.items():
        out += [f"--{boundary}".encode(), crlf,
                f'Content-Disposition: form-data; name="{k}"'.encode(),
                crlf, crlf, str(v).encode(), crlf]
    for k, (name, data, ctype) in files.items():
        out += [f"--{boundary}".encode(), crlf,
                f'Content-Disposition: form-data; name="{k}"; '
                f'filename="{name}"'.encode(), crlf,
                f"Content-Type: {ctype}".encode(), crlf, crlf, data, crlf]
    out.append(f"--{boundary}--".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


class Gateway:
    """Thin client for one gateway + model."""

    def __init__(self, api_key, base_url=DEFAULT_BASE, model=DEFAULT_MODEL,
                 timeout=180, poll_interval=4.0, poll_timeout=360.0):
        if not api_key:
            raise GatewayError("no gateway api key configured")
        self.api_key = api_key
        self.base = base_url.rstrip("/")
        self.model = model
        self.timeout = int(timeout)
        self.poll_interval = float(poll_interval)
        self.poll_timeout = float(poll_timeout)

    # -- transport ---------------------------------------------------------
    def _auth(self, extra=None):
        h = {"Authorization": f"Bearer {self.api_key}",
             "User-Agent": "ai-sprite-flow/0.1"}
        if extra:
            h.update(extra)
        return h

    def _json(self, path, body, method="POST"):
        data = json.dumps(body).encode("utf-8")
        status, raw, headers = _request(
            self.base + path, data=data, method=method,
            headers=self._auth({"Content-Type": "application/json"}),
            timeout=self.timeout)
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            raise GatewayError(f"{path}: non-JSON reply {raw[:300]!r}")
        return obj, headers

    # -- Files API ---------------------------------------------------------
    def upload(self, path, purpose="vision"):
        """Upload one local file; return its ``file-...`` id."""
        path = Path(path)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        payload, ctype_hdr = _multipart(
            {"purpose": purpose},
            {"file": (path.name, path.read_bytes(), ctype)})
        status, raw, _ = _request(
            self.base + "/v1/files", data=payload, method="POST",
            headers=self._auth({"Content-Type": ctype_hdr}),
            timeout=self.timeout)
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            raise GatewayError(f"/v1/files: non-JSON reply {raw[:300]!r}")
        fid = obj.get("id") or (obj.get("file") or {}).get("id")
        if not fid:
            raise GatewayError(f"/v1/files: no file id in reply {obj}")
        return fid

    # -- pricing / generation ---------------------------------------------
    def build_body(self, prompt, opts=None, *, strict=None, quote_id=None,
                   max_price_rub=None):
        body = {"model": self.model, "prompt": prompt,
                "opts": dict(opts or {})}
        if strict is not None:
            body["strict"] = bool(strict)
        if quote_id:
            body["quote_id"] = quote_id
        if max_price_rub is not None:
            body["max_price_rub"] = float(max_price_rub)
        return body

    def quote(self, prompt, opts=None, *, strict=None, max_price_rub=None):
        """Free price quote (no charge).  Same body as ``generate``."""
        obj, _ = self._json("/api/media/price",
                            self.build_body(prompt, opts, strict=strict,
                                            max_price_rub=max_price_rub))
        if not obj.get("ok", False):
            raise GatewayError(f"price rejected: {obj}")
        return obj

    def submit(self, prompt, opts=None, *, strict=None, quote_id=None,
               max_price_rub=None):
        obj, headers = self._json(
            "/api/media/generate",
            self.build_body(prompt, opts, strict=strict, quote_id=quote_id,
                            max_price_rub=max_price_rub))
        if not obj.get("ok", False):
            raise GatewayError(f"generate rejected: {obj}")
        job_id = obj.get("jobId")
        if not job_id:
            raise GatewayError(f"generate: no jobId in reply {obj}")
        return obj, headers

    def wait(self, job_id):
        """Poll ``/api/media/jobs/{id}`` until success/fail or timeout."""
        deadline = time.time() + self.poll_timeout
        last = {}
        while time.time() < deadline:
            obj, _ = self._json(f"/api/media/jobs/{job_id}", {}, method="GET")
            last = obj
            status = str(obj.get("status", "")).lower()
            if status in ("success", "succeeded", "done", "completed"):
                return obj
            if status in ("fail", "failed", "error", "cancelled"):
                raise GatewayError(f"job {job_id} failed: {obj}")
            time.sleep(self.poll_interval)
        raise GatewayError(f"job {job_id} timed out after {self.poll_timeout}s; "
                           f"last status {last}")

    def download(self, url, dest):
        """Fetch a result URL and write it to ``dest``."""
        _, raw, headers = _request(url, timeout=self.timeout)
        if not raw:
            raise GatewayError(f"empty download from {url}")
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        return dest

    # -- orchestration -----------------------------------------------------
    def generate(self, prompt, refs=None, opts=None, *, purpose="vision",
                 dry_run=False, strict=None, max_price_rub=None, dest=None,
                 log=print):
        """Upload refs -> quote -> (dry_run stop) -> submit -> wait -> download.

        ``refs`` is a list of local image paths; each is uploaded and passed in
        ``opts.input_file_ids``.  With ``dry_run`` the flow stops after the free
        quote and returns the quote dict (no job, no charge) — this is how the
        request shape is validated before a live key is trusted.
        """
        opts = dict(opts or {})
        uploaded = []
        for ref in refs or []:
            fid = self.upload(ref, purpose=purpose)
            uploaded.append(fid)
            log(f"  uploaded {Path(ref).name} -> {fid}")
        if uploaded:
            opts.setdefault("input_file_ids", [])
            opts["input_file_ids"] = list(opts["input_file_ids"]) + uploaded

        q = self.quote(prompt, opts, strict=strict, max_price_rub=max_price_rub)
        log(f"  quote: {q.get('priceRub')} RUB  basis={q.get('chargeBasis')}  "
            f"expires {q.get('expiresAt')}")
        if dry_run:
            return {"dry_run": True, "quote": q, "uploaded": uploaded,
                    "opts": opts}

        job, headers = self.submit(prompt, opts, strict=strict,
                                   quote_id=q.get("quoteId"),
                                   max_price_rub=max_price_rub)
        job_id = job["jobId"]
        log(f"  job {job_id} submitted")
        done = self.wait(job_id)
        urls = done.get("resultUrls") or done.get("result_urls") or []
        if not urls:
            raise GatewayError(f"job {job_id} succeeded but returned no "
                               f"resultUrls: {done}")
        if dest is not None:
            self.download(urls[0], dest)
            log(f"  saved {dest}")
        return {"job_id": job_id, "quote": q, "job": done,
                "url": urls[0], "uploaded": uploaded, "opts": opts,
                "cost_rub": done.get("cost_rub")
                or headers.get("x-pv-cost-rub")}
