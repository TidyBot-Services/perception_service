"""Pluggable perception backends.

Phase 1 ships ``sim_passthrough`` only. New backends drop in by implementing
the ``Backend`` protocol and registering in ``BACKENDS``.

Each backend takes the same request shape (target_names, camera_names, …)
and returns ``{"objects": [...], "arm_base": [x,y,z], "backend": <name>,
"elapsed_ms": float}`` so callers can swap backends transparently.
"""

import time
from typing import Optional

import httpx

from .config import Config


class BackendError(Exception):
    """Raised when a backend can't satisfy a request."""


class SimPassthroughBackend:
    """Forward /perceive to the sim's /perceive endpoint.

    Today, the sim returns ground-truth segmentation. This is a placeholder
    while we wire the architecture; future backends will return real NN
    perception without changing the caller's API.
    """

    name = "sim_passthrough"

    def __init__(self, sim_url: str, timeout_s: float):
        self._url = sim_url.rstrip("/") + "/perceive"
        self._timeout = timeout_s

    def health(self) -> dict:
        try:
            with httpx.Client(timeout=2.0) as c:
                r = c.get(self._url.rsplit("/", 1)[0] + "/task/info")
                return {"ok": r.status_code == 200, "sim_url": self._url}
        except Exception as e:
            return {"ok": False, "error": str(e), "sim_url": self._url}

    def perceive(self, body: dict) -> dict:
        # body keys: env_id, target_names, camera_names, min_pixels, max_depth_mm
        # The sim's /perceive doesn't know about env_id (it's per-process), so drop it.
        forward = {k: v for k, v in body.items() if k != "env_id"}
        t0 = time.time()
        try:
            with httpx.Client(timeout=self._timeout) as c:
                r = c.post(self._url, json=forward)
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPError as e:
            raise BackendError(f"sim_passthrough failed: {e}") from e
        if "error" in data:
            raise BackendError(f"sim returned error: {data['error']}")
        elapsed_ms = (time.time() - t0) * 1000.0
        # Pass through everything sim returns, then add metadata.
        data["backend"] = self.name
        data["elapsed_ms"] = round(elapsed_ms, 1)
        return data


class _StubBackend:
    """Placeholder for future backends so /backends listing always shows them."""

    def __init__(self, name: str, url: str):
        self.name = name
        self._url = url

    def health(self) -> dict:
        return {"ok": False, "error": "not implemented (Phase 2+)", "url": self._url or "<unset>"}

    def perceive(self, body: dict) -> dict:
        raise BackendError(f"{self.name} backend not implemented yet")


def build_backend(name: Optional[str] = None):
    chosen = (name or Config.BACKEND).lower()
    if chosen == "sim_passthrough":
        return SimPassthroughBackend(Config.SIM_URL, Config.REQUEST_TIMEOUT_S)
    if chosen == "groundedsam":
        return _StubBackend("groundedsam", Config.GROUNDEDSAM_URL)
    if chosen == "yolo":
        return _StubBackend("yolo", Config.YOLO_URL)
    if chosen == "ensemble":
        return _StubBackend("ensemble", "")
    raise BackendError(f"unknown backend {chosen!r}")


# Mutable singleton so /backends/select can swap at runtime.
class BackendManager:
    def __init__(self):
        self._current = build_backend()

    def current(self):
        return self._current

    def select(self, name: str):
        self._current = build_backend(name)
        return self._current.name
