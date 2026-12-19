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

import hashlib
import json
import mimetypes
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DEFAULT_BASE = "https://plusvibeapi.ru"
DEFAULT_MODEL = "nano-banana-2.1"
# Job polling backs off from the first step up to ``poll_interval``: a fast job
# is picked up in half a second instead of a full interval, while a slow one
# costs no more requests than the old fixed interval did.
DEFAULT_BACKOFF = (0.5, 1.0, 2.0)
UPLOAD_WORKERS = 3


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
                 timeout=180, poll_interval=4.0, poll_timeout=360.0,
                 file_cache=None, upload_workers=UPLOAD_WORKERS,
                 backoff=DEFAULT_BACKOFF):
        if not api_key:
            raise GatewayError("no gateway api key configured")
        self.api_key = api_key
        self.base = base_url.rstrip("/")
        self.model = model
        self.timeout = int(timeout)
        self.poll_interval = float(poll_interval)
        self.poll_timeout = float(poll_timeout)
        self.backoff = tuple(backoff) or DEFAULT_BACKOFF
        self.file_cache = Path(file_cache) if file_cache else None
        self.upload_workers = max(1, int(upload_workers))
        self.timing = {}
        # Cached vs fresh uploads are counted separately so a retry that only
        # changes the prompt can be shown to skip the network entirely.
        self.uploads = {"network": 0, "cached": 0}
        self._lock = threading.Lock()

    # -- timings -----------------------------------------------------------
    def _mark(self, stage, started):
        with self._lock:
            self.timing[stage] = round(self.timing.get(stage, 0.0)
                                       + (time.time() - started), 3)

    # -- transport ---------------------------------------------------------
    def _auth(self, extra=None):
        h = {"Authorization": f"Bearer {self.api_key}",
             "User-Agent": "ai-sprite-flow/0.1"}
        if extra:
            h.update(extra)
        return h

    def _json(self, path, body, method="POST"):
        data = (None if method.upper() == "GET"
                else json.dumps(body).encode("utf-8"))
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
    @staticmethod
    def _content_key(path, purpose):
        path = Path(path)
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return hashlib.sha256(
            f"{purpose}|{h.hexdigest()}".encode()).hexdigest()

    def _cache_get(self, key):
        if not self.file_cache or not self.file_cache.is_file():
            return None
        try:
            return json.loads(self.file_cache.read_text()).get(key)
        except Exception:
            return None

    def _cache_put(self, key, fid, name):
        """Record one uploaded id.

        Uploads run in a small thread pool, so the read-modify-write of the
        shared cache file must be serialised: concurrent writers would
        otherwise drop each other's entries and race on one temp filename.
        """
        if not self.file_cache:
            return
        with self._lock:
            self.file_cache.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = json.loads(self.file_cache.read_text())
            except Exception:
                data = {}
            data[key] = {"id": fid, "name": name, "at": time.time()}
            tmp = self.file_cache.with_suffix(
                f"{self.file_cache.suffix}.{os.getpid()}."
                f"{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps(data, indent=1))
            tmp.replace(self.file_cache)

    def upload(self, path, purpose="vision"):
        """Upload one local file; return its ``file-...`` id.

        Uploads are cached by content hash in ``file_cache`` when that path is
        given, so a retry that only changes the prompt reuses the ids from the
        first attempt instead of pushing the same bytes again.
        """
        path = Path(path)
        key = self._content_key(path, purpose)
        cached = self._cache_get(key)
        if cached and cached.get("id"):
            with self._lock:
                self.uploads["cached"] += 1
            return cached["id"]
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        payload, ctype_hdr = _multipart(
            {"purpose": purpose},
            {"file": (path.name, path.read_bytes(), ctype)})
        status, raw, _ = _request(
            self.base + "/v1/files", data=payload, method="POST",
            headers=self._auth({"Content-Type": ctype_hdr}),
            timeout=self.timeout)
        with self._lock:
            self.uploads["network"] += 1
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            raise GatewayError(f"/v1/files: non-JSON reply {raw[:300]!r}")
        fid = obj.get("id") or (obj.get("file") or {}).get("id")
        if not fid:
            raise GatewayError(f"/v1/files: no file id in reply {obj}")
        self._cache_put(key, fid, path.name)
        return fid

    def upload_many(self, paths, purpose="vision", workers=None, log=print):
        """Upload several files concurrently; returns ids in input order.

        The files are independent, so a small pool cuts the wall-clock cost of
        a multi-reference bundle from the sum of the uploads to the slowest
        one.  Uploads that hit the content cache return immediately.
        """
        paths = [Path(p) for p in paths]
        if len(paths) <= 1:
            out = []
            for p in paths:
                fid = self.upload(p, purpose=purpose)
                out.append(fid)
                log(f"  uploaded {p.name} -> {fid}")
            return out
        workers = min(self.upload_workers if workers is None else workers,
                      len(paths))
        out = [None] * len(paths)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {i: pool.submit(self.upload, p, purpose)
                    for i, p in enumerate(paths)}
            for i, fut in futs.items():
                try:
                    out[i] = fut.result()
                except Exception as exc:  # retried serially below
                    out[i] = exc
        # A single failed upload must not sink the whole bundle: retry the
        # stragglers one at a time (a gateway that chokes on concurrency, or a
        # transient 5xx, then still completes) before giving up.
        for i, res in enumerate(out):
            if isinstance(res, Exception):
                for attempt in range(2):
                    try:
                        out[i] = self.upload(paths[i], purpose=purpose)
                        break
                    except Exception as exc:
                        res = exc
                else:
                    raise GatewayError(
                        f"upload failed for {paths[i].name} after 3 tries: "
                        f"{res}")
                log(f"  upload retry ok {paths[i].name} (serial)")
        for p, fid in zip(paths, out):
            log(f"  uploaded {p.name} -> {fid}")
        return out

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
        """Poll ``/api/media/jobs/{id}`` until success/fail or timeout.

        The interval starts at ``backoff[0]`` (0.5 s) and grows through the
        configured steps up to ``poll_interval``, so a job that finishes in a
        second is collected almost immediately without ever polling faster
        than the gateway's own latency budget.
        """
        deadline = time.time() + self.poll_timeout
        steps = list(self.backoff) + [self.poll_interval]
        attempts = 0
        last = {}
        while time.time() < deadline:
            obj, _ = self._json(f"/api/media/jobs/{job_id}", {}, method="GET")
            last = obj
            status = str(obj.get("status", "")).lower()
            if status in ("success", "succeeded", "done", "completed"):
                return obj
            if status in ("fail", "failed", "error", "cancelled"):
                raise GatewayError(f"job {job_id} failed: {obj}")
            delay = steps[min(attempts, len(steps) - 1)]
            attempts += 1
            time.sleep(delay)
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

    def capabilities(self, model=None):
        """``GET /v1/model-capabilities/{model}`` — read-only, never charges.

        A missing or unreachable endpoint is not an error: the flow treats
        ``supported`` as unknown and simply does not use optional batch fields,
        so an old gateway keeps working.
        """
        model = model or self.model
        try:
            obj, _ = self._json(f"/v1/model-capabilities/{model}", {},
                                method="GET")
        except (GatewayError, urllib.error.URLError, OSError) as exc:
            return {"supported": None, "reason": str(exc), "raw": {}}
        caps = obj.get("capabilities") or obj.get("opts") or obj
        return {"supported": True, "raw": obj, "opts": caps}

    def supported_option(self, name, model=None):
        """True when the gateway explicitly advertises ``name`` in its opts."""
        caps = self.capabilities(model)
        if not caps.get("supported"):
            return False
        opts = caps.get("opts") or {}
        if isinstance(opts, (list, tuple)):
            return name in opts
        return bool(opts.get(name))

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
        t0 = time.time()
        uploaded = self.upload_many(refs or [], purpose=purpose, log=log)
        self._mark("upload", t0)
        if uploaded:
            opts.setdefault("input_file_ids", [])
            opts["input_file_ids"] = list(opts["input_file_ids"]) + uploaded

        t0 = time.time()
        q = self.quote(prompt, opts, strict=strict, max_price_rub=max_price_rub)
        self._mark("quote", t0)
        log(f"  quote: {q.get('priceRub')} RUB  basis={q.get('chargeBasis')}  "
            f"expires {q.get('expiresAt')}")
        if dry_run:
            return {"dry_run": True, "quote": q, "uploaded": uploaded,
                    "uploads": dict(self.uploads),
                    "opts": opts, "timing": dict(self.timing)}

        t0 = time.time()
        job, headers = self.submit(prompt, opts, strict=strict,
                                   quote_id=q.get("quoteId"),
                                   max_price_rub=max_price_rub)
        self._mark("submit", t0)
        job_id = job["jobId"]
        log(f"  job {job_id} submitted")
        t0 = time.time()
        done = self.wait(job_id)
        self._mark("poll", t0)
        urls = done.get("resultUrls") or done.get("result_urls") or []
        if not urls:
            raise GatewayError(f"job {job_id} succeeded but returned no "
                               f"resultUrls: {done}")
        if dest is not None:
            t0 = time.time()
            self.download(urls[0], dest)
            self._mark("download", t0)
            log(f"  saved {dest}")
        return {"job_id": job_id, "quote": q, "job": done,
                "url": urls[0], "uploaded": uploaded, "opts": opts,
                "upload_count": len(uploaded),
                "uploads": dict(self.uploads),
                "timing": dict(self.timing),
                "cost_rub": done.get("cost_rub")
                or headers.get("x-pv-cost-rub")}
