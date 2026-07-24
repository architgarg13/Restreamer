# Restreamer — Windows installer + guided setup app

A client-facing desktop app that streams a site's CCTV cameras to your cloud MediaMTX
(`rtsp://103.150.187.51:8554/<pushed_stream>`). The client runs one installer, then a
**guided wizard** walks them through everything; afterwards it streams **in the background,
auto-starting on every power-on**.

## What the client experiences

1. **Run `RestreamerSetup.exe`** → UAC prompt (grants permissions), installs the app,
   ensures the WebView2 runtime, creates a **Desktop icon**, adds a firewall rule, and
   registers an **auto-start-on-boot** task.
2. **App opens a guided wizard** (native window, no browser):
   - **Permissions** — shows admin / auto-start / firewall; a *Grant / Fix* button.
   - **Connect to server** — checks the cloud is reachable; on failure lists the concrete
     *possible issues* (no internet / DNS / port blocked).
   - **Add cameras** —
     - *Quick*: scan the network → pick a camera → enter username/password → if that
       fails, paste the RTSP URL → **see a live preview frame** → enter the `pushed_stream`
       number → start.
     - *Bulk*: upload/paste a `name, rtsp, pushed_stream` list → import & start all.
   - **Streaming** — a live **"data is flowing to the cloud"** animation per camera, with a
     *"keep this running — closing the window keeps it in the background"* banner.

Streaming runs in a **detached background worker**, so closing the window never stops it,
and the same worker auto-starts after reboot.

## Architecture

```
 RestreamerSetup.exe (Inno Setup, admin)
   ├─ installs restreamer.exe + WebView2 runtime
   ├─ Desktop + Start-Menu icons
   ├─ firewall allow-rule
   └─ ONSTART Scheduled Task → restreamer.exe --background  (streams on every boot)

 restreamer.exe
   ├─ (default / desktop icon)  → GUI: pywebview window onto 127.0.0.1:8080
   └─ --background              → headless worker: FastAPI + engine, streams silently
   The GUI ensures a --background worker is running and just shows a window onto it, so
   closing the window keeps streaming. Config is shared via %ProgramData%\Restreamer\cameras.conf.
```

## Build (one time, on Windows — produces the installer)

- **GitHub Actions (recommended):** run the **Build Restreamer** workflow
  (`.github/workflows/build-agent.yml`). It bundles a static ffmpeg into `restreamer.exe`,
  fetches the WebView2 bootstrapper, and compiles `RestreamerSetup.exe`. Download the
  `RestreamerSetup` artifact.
- **Locally:** `agent\build.ps1` builds `dist\restreamer.exe`; then compile the installer
  with Inno Setup (`ISCC.exe installer\restreamer.iss`) after placing
  `installer\MicrosoftEdgeWebview2Setup.exe`.

## Camera list format (bulk import / server-fetch later)

One camera per line, comma **or** pipe separated, `#` disables a line:

```
name, rtsp_url, pushed_stream
cam150, rtsp://admin:YourPass%40123@11.11.76.150:554/profile1, 150
```

- URL-encode special chars in the password (`@` → `%40`).
- `pushed_stream` may be a bare number (`150` → `pushedstream_150`) or a full path.
- Each `pushed_stream` must be **unique** (MediaMTX allows one publisher per path).

## Modules (in `agent/`)

| file | role |
|------|------|
| `main.py` | entrypoint: default GUI, `--background` worker, `--probe`, legacy `--serve` |
| `app.py` | pywebview window + ensures/attaches the detached background worker |
| `server.py` | FastAPI: status/control + wizard endpoints (permissions, server-check, discovery, camera test/preview/add, bulk import) |
| `stream.py` | one ffmpeg per camera, `-c copy`, reconnect, live-flow via `out_time` |
| `discovery.py` | subnet scan (port 554) + common-path RTSP resolver |
| `preview.py` | single-frame JPEG snapshot |
| `servercheck.py` | cloud reachability + human "possible issues" |
| `installer.py` | schtasks auto-start + firewall + status checks |
| `store.py` | persistent shared config in `%ProgramData%\Restreamer` |
| `wizard.py` / `dashboard.py` | wizard UI / live-flow dashboard (served pages) |
| `conf_loader.py` | parse pipe/CSV camera lists |

## Notes / requirements

- **WebView2 runtime** is required for the native window; the installer ensures it.
- The boot task runs headless as SYSTEM (no window) — intentional: boot = silent
  streaming; the desktop icon opens a window that attaches to it.
- `deploy/deploy.py` (SSH one-command remote install from the earlier design) is retained
  as an optional path but the **installer is now the primary distribution**. Its remote
  `--probe` needs a console build; the in-app wizard replaces it for camera testing.
- Verified end-to-end on Linux (MediaMTX + synthetic camera): all wizard endpoints,
  live-flow, preview JPEG, single + bulk add, config persistence, reconnect.
