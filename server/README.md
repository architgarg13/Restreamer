# Restreamer Server (Dockerized MediaMTX + control API)

Runs the cloud receiver as three containers, exposing **only port 8554** (the single open
port). An HAProxy demux on 8554 routes RTSP to MediaMTX and HTTP to the control API, so the
`/get_url` allocation, the dashboard, and the camera RTSP publish all ride the same port.

```
 client ──▶ :8554 (HAProxy)
              ├─ RTSP  ─▶ mediamtx  (publish + reads, TCP)
              └─ HTTP  ─▶ control   (/get_url, /auth, dashboard)
```

## Run

```bash
cp .env.example .env      # set PUBLIC_HOST; for a busy test box set HOST_PORT=18554
docker compose up -d --build
docker compose logs -f control     # human-readable allocation + auth decisions
```

## How a camera gets a stream (exclusive one-camera↔one-path binding)

1. Client calls `POST http://<host>:8554/get_url` → gets a **never-reused** path +
   a random **token**:
   ```json
   { "path": "pushedstream_1", "token": "abc…",
     "rtsp_publish_url": "rtsp://publish:abc…@<host>:8554/pushedstream_1" }
   ```
2. The camera publishes to that `rtsp_publish_url`.
3. MediaMTX asks the control `/auth` hook on every publish; it **allows only if the token
   matches that path**. Wrong token or wrong path → denied. So a camera is locked to its one
   path, and a path only accepts its one camera. Reads are open (RTSP).

## Dashboard

Open `http://<host>:8554/` → every allocated stream with live/offline/reserved state,
bitrate, viewers, bound camera, uptime, last-seen. Auto-refreshes.

## Alerts

The control service polls MediaMTX and fires **offline/recovery** alerts on transitions.
Configure a webhook and/or Telegram in `.env` (unset = log only).

## Endpoints (control, via 8554 HTTP)

| method | path | purpose |
|--------|------|---------|
| POST | `/get_url` | allocate a fresh path + token (body optional `{camera_id}`) |
| POST | `/auth` | MediaMTX auth hook (internal) |
| GET | `/` | health dashboard |
| GET | `/api/streams` | dashboard JSON |
| DELETE | `/api/streams/{path}` | release/reclaim a path |

## Files

- `haproxy/haproxy.cfg` — single-port RTSP/HTTP demux.
- `mediamtx/mediamtx.yml` — auth delegated to control, clean `info` logs, RTSP-TCP only.
- `control/` — FastAPI: allocator, auth hook, poller, dashboard, alerts (SQLite registry).

## Notes

- Browser HLS/WebRTC viewing is off (those ports are closed) — view via RTSP on 8554.
- Behind the TCP demux, MediaMTX/control see HAProxy's IP; the dashboard keys on the bound
  camera name rather than client IP (add PROXY protocol later if real IPs are needed).
