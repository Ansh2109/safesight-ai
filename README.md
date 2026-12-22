# SafeSight AI

**SCETATHON 2.0 · AH-04 · Phase 0 complete · 22 December 2026**

SafeSight AI is a proposed local monitoring application. A webcam observes a worker, a PPE-trained detector looks for evidence of a missing helmet or vest, and a zone rule checks for restricted entry. The supervisor should receive one timely alert per episode and a timestamped image to review.

**This folder contains planning documents only.** The [official competition guidelines](https://www.scetathon.com/guidelines) reserve implementation for the 24-hour event on 29–30 January 2027. There is no runnable app, repository, installer or trained project model yet. Start development only at the authorised kickoff. SafeSight is intended for decision support and cannot replace safety procedures or human supervision.

## What to do now

1. Check registration by **26 December 2026**. Prepare the idea PDF and video for **1 January 2027** using the [competition checklist and slide outline](docs/COMPETITION.md).
2. Review the [product requirements](docs/PRD.md) and [system diagrams](docs/ARCHITECTURE.md). The three demo outcomes are real detection, timestamped evidence and immediate alerts.
3. Decide which model can be used based on event terms, provenance and licences. [The candidate comparison](docs/MODEL_CARD.md) flags weak missing-vest results and gives an evaluation plan.
4. Keep the [disclosure register](docs/EXTERNAL_RESOURCES.md) current. For future Codex work read [AGENTS.md](AGENTS.md) and [the handoff](docs/PROGRESS.md).

## Phase 0 deliverables

| Requested decision | Where to find it |
|---|---|
| 1–4 · Environment, missing software, versions and GPU | [Laptop inventory and dependency matrix](docs/ENVIRONMENT.md) |
| 5 · PPE model strategy | [Model card and artifact checks](docs/MODEL_CARD.md) |
| 6 · Complete product requirements | [PRD, acceptance gates, nine pages and metrics](docs/PRD.md) |
| 7 · Architecture | [Data flow and state diagrams](docs/ARCHITECTURE.md) · [API boundaries](docs/API.md) · [Security](docs/SECURITY.md) |
| 8 · Database | [Entity diagram, integrity and recovery](docs/DATABASE.md) |
| 9–10 · Milestones and risks | [24-hour plan](docs/PLAN.md) · [18 scenarios and benchmarks](docs/TESTING.md) |
| 11 · Competition-compliant next steps | [Submission guide](docs/COMPETITION.md) · [Future live demonstration](docs/DEMO_GUIDE.md) |

## Planned Windows workflow after kickoff

These are targets for the future build. **No commands below are needed to open the plans.** At implementation replace this section with commands verified in a fresh checkout.

### Installation and dependencies

Use Windows 11 x64, PowerShell, Git, Node 24 LTS, npm and uv-managed Python 3.12 in an isolated virtual environment. This machine has the required Node and Git tools. Python 3.12 still needs provisioning. Put large caches, temporary downloads, virtual environment, weights and private media on A: as described in the [setup plan](docs/ENVIRONMENT.md).

Once written, `.\scripts\check_environment.ps1` should check free space, interpreters, driver, native libraries, ports and model availability without opening a camera. `.\scripts\setup.ps1` should create the backend environment, install from approved locks for GPU or CPU, run migrations, prepare private storage and guide first admin creation. The frontend should install using `npm.cmd ci` after its lock exists.

### Model and startup

Register a reviewed local model by approved filename, revision, licence, digest, input specification and label mapping. Verify the file before loading. Use only an approved artifact. Confirm actual execution device in diagnostics. A missing model must leave a clearly labelled preview-only mode.

The target single launcher is `.\scripts\start.ps1` with `.\scripts\stop.ps1` for graceful shutdown. The planned manual equivalent is one Uvicorn process on `127.0.0.1:8000` from the backend and Vite on `127.0.0.1:5173` from the frontend. Vite proxies the API and socket. Open the frontend, sign in and check health. No public binding or multiple camera-owning workers.

### First monitoring session

- **Webcam** · In Cameras choose local webcam, device 0, provide name and location, request 1280 × 720, test the view and check the actual mode. Start monitoring. Verify the worker's head, torso and feet fit.
- **CCTV** · After Phase 8, have an admin provision the authorised RTSP destination and protected credentials, then select its reference and test. Never paste credential-bearing URLs into logs or shared documents.
- **Mobile IP** · After Phase 8, use a compatible streaming app on the same authorised LAN. Provision the exact permitted HTTP MJPEG destination and verify frames. Keep the dashboard bound to localhost.
- **Restricted area** · In Zones select the camera, click at least three non-collinear points on the floor, name and colour the polygon, enable restriction, choose the PPE policy and priority, then save. Resize to confirm alignment. Use a harmless test boundary.
- **Review** · Follow [the demo sequence](docs/DEMO_GUIDE.md). Check the snapshot, time, acknowledgement and review after a refresh. Stop the source and verify release.

### Tests and troubleshooting

Future PowerShell test commands are listed in [AGENTS.md](AGENTS.md). Run the [hardware protocol](docs/TESTING.md) separately.

| Symptom | First check |
|---|---|
| GPU listed but inference uses CPU | Inspect torch build inside the project environment, matching CUDA libraries and actual ONNX provider placement. Global torch is CPU-only. |
| Setup runs out of space | Check C: and A: including temporary and cache locations. Stop and preserve data. |
| No image | Check Windows camera permissions, another app using the device, selected index and last successful frame. |
| PPE unavailable or uncertain | Check approved labels, file integrity, head and torso visibility, lighting and association. Never force unknown to compliant. |
| Live view but no alert | Check AI readiness, rule version, membership, duration, socket connection and persisted history independently. |
| Evidence pending or missing | Check free space, protected folder rights and the evidence status. Do not replace a missed capture with a later frame. |
