"""FastAPI app exposing the perception facade over HTTP.

Endpoints
---------
GET  /health                — readiness + current backend
GET  /backends              — list all backends and their status
POST /backends/select       — admin: switch active backend at runtime
POST /perceive              — main entry; matches sim's /perceive shape
"""

from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .backends import BackendError, BackendManager
from .config import Config


class PerceiveRequest(BaseModel):
    env_id: Optional[str] = None
    target_names: Optional[list[str]] = None
    camera_names: Optional[list[str]] = None
    min_pixels: int = 50
    max_depth_mm: int = 5000


class SelectBackendRequest(BaseModel):
    name: str


def create_app() -> FastAPI:
    app = FastAPI(
        title="perception_service",
        description="HTTP facade for object detection (sim ground-truth today, NN backends later)",
        version="0.1.0",
    )
    mgr = BackendManager()

    @app.get("/health")
    def health():
        b = mgr.current()
        return {
            "status": "ok",
            "service": "perception_service",
            "backend": b.name,
            "backend_health": b.health(),
            "available_backends": ["sim_passthrough", "groundedsam", "yolo", "ensemble"],
        }

    @app.get("/backends")
    def list_backends():
        return {
            "current": mgr.current().name,
            "backends": [
                {"name": "sim_passthrough", "status": "active" if mgr.current().name == "sim_passthrough" else "available"},
                {"name": "groundedsam", "status": "stub"},
                {"name": "yolo", "status": "stub"},
                {"name": "ensemble", "status": "stub"},
            ],
        }

    @app.post("/backends/select")
    def select_backend(req: SelectBackendRequest):
        try:
            new_name = mgr.select(req.name)
            return {"ok": True, "backend": new_name}
        except BackendError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/perceive")
    def perceive(req: PerceiveRequest):
        body = req.dict()
        if body.get("env_id") is None:
            body["env_id"] = Config.DEFAULT_ENV
        try:
            return mgr.current().perceive(body)
        except BackendError as e:
            raise HTTPException(status_code=502, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")

    return app


app = create_app()
