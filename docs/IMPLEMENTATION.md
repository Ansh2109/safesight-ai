# Implementation map · 23 December 2026

This describes the local pre-event code. The longer Phase 0 requirements remain design targets. Do not submit this build as competition work.

## Follow one frame

**23 December update.** A preview starts with `POST /api/v1/cameras/{id}/start?analyze=false`. Normal monitoring defaults to analysis enabled. Starting an active camera in a conflicting mode returns HTTP 409. Stop it before changing modes. Capture session IDs distinguish frames and stream URLs across reconnects. Preview does not load inference, run the policy or capture incident pictures. Its health endpoint reports open stream requests, which can differ from the number of people watching.

Camera policy `profile` accepts `manual` (default, including previously saved policies) or `sensitive`. The latter uses separate thresholds. Only visible, unambiguous worker matches have a PPE rectangle in source coordinates. The analysis status distinguishes CUDA, CPU and explicit fallback warnings.

1. [FastAPI](../backend/app/main.py) handles local requests and runs migrations. A file lock prevents a second backend using the same data directory. React and the API share one origin. [Authentication](../backend/app/auth.py) stores Argon2 password hashes and server-side sessions. Every write needs an application header and signed-in writes also need the session's CSRF token.
2. The [camera owner](../backend/app/camera.py) is the only component that reads from that webcam. It publishes the newest frame. Other threads can read this frame without blocking capture. Repeat starts reuse the owner. Failed reads release the device and retry. A reconnect starts a fresh session. Changing device or resolution with saved boundaries is blocked until they are removed.
3. [Inference](../backend/app/inference.py) checks the three model files, converts pixels to the model's RGB input and undoes the padding on its output. Non-maximum suppression removes duplicate boxes. The tracker links person boxes between nearby frames. These temporary numbers can change after loss, occlusion or configuration changes.
4. [Rules](../backend/app/rules.py) validate normalized polygons and [safety logic](../backend/app/safety.py) checks per-worker evidence. Ambiguous matches stay unknown. Overlapping requirements are combined. A zone may inherit defaults or provide a replacement. Each restricted zone is independent. Camera quality failures pause assessment. The app cannot detect all visibility failures, carried equipment or identity switches.
5. The [analysis loop](../backend/app/pipeline.py) draws only matching detections. The JPEG preview remains available while models load. The stored snapshot comes from the confirmation frame. [Incident storage](../backend/app/incidents.py) commits the event and incident together after writing evidence. A failed snapshot is flagged. Pending checks clear on uncertainty. Lost active cases require review. Acknowledgement and review are separate actions. Explicit closure is available for cases requiring review. A confirmed episode generates one alert, without periodic reminders.
6. [React](../frontend/src/Workspace.tsx) uses a shared server stream, real status queries, a WebSocket event cursor, [polygon editing](../frontend/src/features/Zones.tsx) and [incident review](../frontend/src/features/Incidents.tsx). The event endpoint checks committed changes every 150 ms and pushes them to authorised tabs. Reconnect resumes after the last received change. REST history refresh recovers current state.
7. [Reports](../backend/app/reports.py) calculate incident totals and known-item compliance from the stored observations. Compliance divides the compliant item samples by all known item samples. Unknowns are shown separately. With no known samples the dashboard shows a dash. The report period uses India time. An item sample is a measurement, not a unique worker.

## Scope against the original brief

| Original sections | Current implementation and limits |
|---|---|
| 1–3 · Problem and competition | Independent local decision support. No portal action. No deployment or certification claim. The live acceptance scenarios are incomplete. |
| 4–6 · Environment and architecture | Windows x64, uv lock with separate CPU/GPU profiles, Python 3.12.16, local FastAPI, Alembic, SQLite, strict React/TypeScript, npm lock. One Uvicorn process. |
| 7 · Camera | Webcam capture, latest frames, browser preview, test, start, stop, local device registry, JPEG download, health and retries. One real built-in camera tested. Other USB indices can be configured. External hardware, RTSP, mobile camera and recorded media are unverified or absent. |
| 8–10 · AI and workers | Hashed local graphs, CUDA and forced CPU execution, per-camera ByteTrack, visibility gates, one-worker equipment attribution and unknown handling. See class measurements in the model card. No identity recognition. No gloves, boots or goggles. |
| 11–12 · Zones and history | Editable polygons, floor contact, explicit negative PPE timing, versioned policy changes, clearance, review, annotated snapshots and durable changes. Older polygon shapes are not retained after edits. Recalibrate after movement. |
| 13–15 · Experience | Rule explanations, static priority with zone override, alerts with opt-in audio, searchable cases, local analytics and report downloads. No adaptive escalation, replay, heatmap or MQTT. |
| 16–18 · Persistence, APIs and security | [Initial migration](../backend/migrations/versions/001_base.py) and [safety migration](../backend/migrations/versions/002_safety.py). Live route list at [OpenAPI](http://127.0.0.1:8000/docs) when running. WebSocket at `/api/v1/ws/events`. One self-enrolled administrator. Role checks exist, but account administration and camera-specific grants are unfinished. Do not expose this edition on a network. |
| 19–20 · Performance and structure | Latest-only capture and analysis, skips, timing, frame age, process memory, camera status. Real capture here was below target. Aggregate rendering rate, long-run soak, stalled hardware removal and multi-camera throughput require more tests. |
| 21–22 · Testing and documentation | [Test commands](TESTING.md), [results](PROGRESS.md), [external work](EXTERNAL_RESOURCES.md). No submitted demonstration. |
| 23–25 · Priorities and workflow | Working P0 paths in phases 1–7 with partial P1 local configuration, review, reports and analytics. Phase 11 checks run throughout. Hold P2 until the guided physical scenarios pass. |

## Operational limits

The product is intended for a trusted, single-user workstation. Use a private Windows profile and restrict access to `storage`, `.cache` and downloads. The file system contains unblurred images. The application does not implement automated retention, disk encryption, secure deletion, network provisioning or account recovery. Do not upload private evidence to an issue or Git. Back up the complete storage directory only with the service stopped. Keep the SQLite database and its evidence together.

A webcam with automatic exposure may deliver fewer frames in poor light. If the image is dark or blurred, increase lighting and clean the lens. If the camera is unavailable, close other camera applications, check the Windows Camera privacy setting and test the local device index. If inference fails, check the console, the model hashes and the CPU profile. An idle or unavailable analysis badge means the live image alone cannot provide safety coverage.
