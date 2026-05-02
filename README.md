# perception_service

Thin HTTP facade for object detection. Today (Phase 1) it forwards
`/perceive` to a sim's `/perceive` endpoint (sim ground-truth segmentation).
Future backends (GroundedSAM, YOLO, SAM2) drop in without changing caller
code, so the same `sensors.find_objects()` works against sim and real
hardware.

## Why a service

- **API contract today, smart backends tomorrow.** Caller code freezes on
  this endpoint; we swap implementations underneath.
- **Sim/hardware parity.** The robot SDK's `find_objects()` always points
  at the same URL. Sim mode forwards to ground truth; hardware mode runs
  GroundedSAM. Dev never knows the difference.
- **Multi-backend routing.** Once NN backends land, you can A/B compare
  ground-truth vs GroundedSAM by flipping `PERCEPTION_BACKEND`.

## Quick start

```bash
git clone https://github.com/TidyBot-Services/perception_service
cd perception_service

conda activate maniskill   # any env with python ≥ 3.10
pip install -r requirements.txt

cp .env.example .env       # tweak SIM_URL / PERCEPTION_PORT if you need to
set -a && source .env && set +a
python -m perception_service
# Listening on http://127.0.0.1:6000
```

Verify:

```bash
curl http://localhost:6000/health
# {"status":"ok","backend":"sim_passthrough", ...}
```

## API

### `GET /health`

```json
{
  "status": "ok",
  "service": "perception_service",
  "backend": "sim_passthrough",
  "backend_health": {"ok": true, "sim_url": "http://localhost:5500/perceive"},
  "available_backends": ["sim_passthrough", "groundedsam", "yolo", "ensemble"]
}
```

### `GET /backends`

Lists every backend and which one is active. Stub backends show as
`status: "stub"` until a Phase 2+ implementation lands.

### `POST /backends/select`

Switch active backend at runtime (no restart needed):

```bash
curl -X POST http://localhost:6000/backends/select \
  -H "Content-Type: application/json" \
  -d '{"name": "sim_passthrough"}'
```

### `POST /perceive`

Main entry; mirrors the sim's `/perceive` request shape so existing callers
don't change. Adds an optional `env_id` for multi-tenant routing once NN
backends arrive.

```bash
curl -X POST http://localhost:6000/perceive \
  -H "Content-Type: application/json" \
  -d '{
    "env_id": "sim-0",
    "target_names": null,
    "camera_names": null,
    "min_pixels": 50,
    "max_depth_mm": 5000
  }'
```

Response (passes through whatever the backend returns, plus metadata):

```json
{
  "objects": [
    {"name": "yogurt_0", "x": 0.51, "y": -2.76, "z": 0.96, "...": "..."}
  ],
  "arm_base": [0.85, -0.87, 0.92],
  "backend": "sim_passthrough",
  "elapsed_ms": 78.4
}
```

## Config

All via env (see `.env.example`).

| Env var | Default | Notes |
|---|---|---|
| `PERCEPTION_HOST` | `127.0.0.1` | Bind address. Use `0.0.0.0` for remote callers. |
| `PERCEPTION_PORT` | `6000` | HTTP port. |
| `PERCEPTION_BACKEND` | `sim_passthrough` | One of `sim_passthrough`, `groundedsam`, `yolo`, `ensemble`. |
| `PERCEPTION_REQUEST_TIMEOUT_S` | `30` | Per-request timeout to the underlying backend. |
| `SIM_URL` | `http://localhost:5500` | sim_passthrough → which sim to forward to. |
| `GROUNDEDSAM_URL` | `""` | Phase 2 — set when GroundedSAM backend ships. |
| `YOLO_URL` | `""` | Phase 3 — set when YOLO backend ships. |
| `PERCEPTION_DEFAULT_ENV` | `default` | env_id used when caller doesn't supply one. |

## Caller integration

`agent_server/robot_sdk/sensors.py`'s `find_objects()` already speaks the
same /perceive shape this service exposes. The only change is to point at
this service:

```python
# In sensors.py find_objects(): prefer PERCEPTION_URL, fall back to PLANNER_URL.
perception_url = os.getenv("PERCEPTION_URL",
                           os.getenv("PLANNER_URL", "http://localhost:5500"))
url = f"{perception_url}/perceive"
```

So setting `PERCEPTION_URL=http://localhost:6000` on the dev/agent side
routes `find_objects` through this service. Unset, behavior is unchanged
(direct sim:5500 — full backwards compatibility).

## Phase plan

### Phase 1 — sim_passthrough (this release)

- Forward to sim's `/perceive`. Zero behavior change vs direct sim hit.
- Adds API contract, monitoring, multi-tenant `env_id` field.
- Architecture parity with `curobo_service` and `vlm_caption_service`.

### Phase 2 — groundedsam

- Pull `RGB + depth` from sim/hardware camera.
- Open-vocabulary detection via existing GroundedSAM service.
- 3D bbox reconstruction from depth.
- Same response shape as sim_passthrough.

### Phase 3 — yolo

- Closed-vocabulary fast detection for known kitchen objects.
- Useful for hardware where speed matters more than open vocabulary.

### Phase 4 — ensemble

- Run multiple backends, pick best per object.
- Confidence weighting; voting on overlapping detections.

## Caveats

- `sim_passthrough` requires the sim's `/perceive` endpoint to be alive.
  Health check verifies via `/task/info` (cheap GET).
- Today there's no caching. If callers re-perceive the same scene many
  times, latency adds up. A future backend can introduce caching keyed on
  `(env_id, camera, frame_id)`.
- The service does not own scene state. It's stateless w.r.t. perception
  and only forwards/runs models on request.
