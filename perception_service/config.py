"""Env-based config. Loaded once at startup."""

import os


class Config:
    HOST = os.environ.get("PERCEPTION_HOST", "127.0.0.1")
    PORT = int(os.environ.get("PERCEPTION_PORT", "6000"))
    LOG_LEVEL = os.environ.get("PERCEPTION_LOG_LEVEL", "info")

    BACKEND = os.environ.get("PERCEPTION_BACKEND", "sim_passthrough")
    REQUEST_TIMEOUT_S = float(os.environ.get("PERCEPTION_REQUEST_TIMEOUT_S", "30"))

    SIM_URL = os.environ.get("SIM_URL", "http://localhost:5500")
    GROUNDEDSAM_URL = os.environ.get("GROUNDEDSAM_URL", "")
    YOLO_URL = os.environ.get("YOLO_URL", "")

    DEFAULT_ENV = os.environ.get("PERCEPTION_DEFAULT_ENV", "default")
