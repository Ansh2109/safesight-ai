# SafeSight AI · Working agreement

## Current scope, 22 December 2026

The user explicitly authorised independent pre-event development. Work on the pre-event branch now, use genuine timestamps and never represent this code or its history as a competition build. The prior restrictions below apply only to a separate competition entry. Keep pre-event code out of any competition submission. Round 1 materials are handled by the user.

## First read

Read [progress](docs/PROGRESS.md), the [competition checklist](docs/COMPETITION.md), [PRD](docs/PRD.md) and [plan](docs/PLAN.md). This is SCETATHON 2.0 AH-04. Deliver genuine local webcam detection of missing helmet, missing vest and restricted entry with immediate dashboard alerts and persistent timestamped reviewable snapshots.

Phase 0 is pre-event planning. Before implementation check the current official rules, actual date, team eligibility and organiser-announced build window. The scheduled sprint is 29–30 January 2027. The arrival deadline is not permission to code. Before kickoff restrict work to research, inventory, designs, diagrams, plans and documentation. Do not create app code, scaffolds, prototypes, project environments, weights or Git history in advance.

At authorised kickoff start Git in this directory. Clearly identify existing Phase 0 documents as prior planning. Never backdate work. Keep incremental commits through each tested step. Declare external work including AI assistance, generated components, models and licences. Preserve the competition submission boundary at cutoff.

## Decisions

- Windows and PowerShell first. Prefer CPython 3.12 in `backend/.venv`, uv locks, Node 24 LTS, npm lock. Verify documented candidates before installation. Avoid global package changes. Use A: for large caches and private storage.
- One local FastAPI/Uvicorn modular monolith, Pydantic, SQLAlchemy repositories, Alembic and SQLite. One capture owner per source. No auto-reload during hardware operation. Start with one real webcam. Workers, bounded latest frames, independent rendering, committed WebSocket events and REST recovery. Release resources on shutdown.
- OpenCV, NumPy, verified Ultralytics YOLO, PyTorch, selected ONNX runtime and per-session ByteTrack. No hidden downloads or untrusted checkpoints. Explicit CPU fallback. Maintain three-state PPE per worker, normalized zones, elapsed time and episode deduplication. Loss of visibility never means resolution.
- Strict TypeScript, React/Vite, Tailwind, shadcn/ui, Lucide, Router, TanStack Query, Hook Form, Zod, React Konva and Recharts. Keep optional features behind verified capabilities. Never fake telemetry, safety results or buttons.
- Follow [architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [database](docs/DATABASE.md) and [security](docs/SECURITY.md). No face recognition. Protected files and sessions, scoped roles, loopback defaults, UTC internally and Asia/Kolkata display.
- At implementation create `backend/app` modules for camera, inference, tracking, safety, streaming, auth, API, services, repositories and reports. Separate `frontend/src` pages, feature components, hooks, clients and schemas. Keep tests with each project. Reserve `ml` for metadata and evaluation, `storage` for private runtime data, `scripts` for Windows workflows and `docs` for decisions.
- Before adding source, exclude virtual environments, caches, dependencies, builds, credentials, local settings, model binaries, camera data, logs, databases, clips and exports from Git. Preserve unrelated files. Never stage sensitive material.

## Working method

Inspect existing work first. Implement, execute, test and correct one phase at a time. Verify official version-specific docs. Prioritise the P0 demonstration, then P1, then P2. Explain choices, failures, commands and verification in beginner-friendly terms. No unsupported claims. Update [progress](docs/PROGRESS.md), [model card](docs/MODEL_CARD.md), [resources](docs/EXTERNAL_RESOURCES.md) and README after meaningful changes.

### Pre-event test commands

Use the commands below from the project directory after running `. .\scripts\env.ps1`. Keep camera access off for ordinary tests. See [implementation](docs/IMPLEMENTATION.md) for capability limits and [testing](docs/TESTING.md) for explicit isolated opt-ins. The original scheduling and planning text is historical. Do not defer the authorised independent work.

```powershell
Push-Location .\backend
.\.venv\Scripts\python.exe -m pytest -q -m "not hardware and not real_model"
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
Pop-Location
Push-Location .\frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run format:check
npm.cmd run test:unit
npm.cmd run build
npm.cmd run test:e2e
Pop-Location
```

Register test markers, pin browser dependencies and separate real camera, real model and mocked suites. Follow [the acceptance protocol](docs/TESTING.md). Record what actually ran and what remains untested.
