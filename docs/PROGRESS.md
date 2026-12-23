# Progress and handoff

## Start here · 23 December 2026

**Phase 1 is complete. All 7 foundation checks passed.** The dashboard opens, the server responds, and accounts survive a restart. The webcam stayed off during this check.

### Phase 1 step by step

| Step | What we built | How we checked it | Result |
|---|---|---|---|
| 1 | Project folders | Found the server, website, database setup and launch files. | ✓ Passed |
| 2 | Separate Python environment | Confirmed the project uses its own Python 3.12 on A:. | ✓ Passed |
| 3 | Required software | Checked the installed Python and website packages. | ✓ Passed |
| 4 | React website | Built the dashboard successfully from its source files. | ✓ Passed |
| 5 | Database | Created a test account, restarted the app and signed back in with the same account. | ✓ Passed |
| 6 | Server and login | Checked server health, sign-in, sign-out and blocked unauthorised access. | ✓ Passed |
| 7 | Connected dashboard | Opened Chrome, signed in, changed a setting, refreshed and verified the saved value. | ✓ Passed |

To repeat the checks, double-click [Phase 1 check.cmd](../Phase%201%20check.cmd) in the project folder. To use the app, open [SafeSight.cmd](../SafeSight.cmd).

### Whole project in order

A phase is a development step. **P0** means all the features needed for the first working demonstration. Phase 1 is one part of P0.

| Phase | Goal | Where we are |
|---|---|---|
| 0 | Decide what to build | **Complete.** Requirements and technical plan saved. |
| 1 | Get the app running | **Complete.** All 7 checks passed. |
| 2 | Show the real webcam | **Working.** Chrome displayed changing 1280 × 720 video. Reconnection was tested with a controlled camera failure. |
| 3 | Detect helmets and vests | **Needs improvement.** The models run on the GPU but often fail to flag a missing helmet or vest. |
| 4 | Follow individual workers | **Partly verified.** IDs stayed stable on repeated images. Moving workers still need testing. |
| 5 | Draw and monitor restricted areas | **Partly verified.** Drawing worked on the webcam. A public image triggered an alert. Physical entry and exit remain to be checked. |
| 6 | Save incidents and pictures | **Working in tests.** Evidence opened and review history survived restart. |
| 7 | Send alerts to the dashboard | **Working in tests.** Two Chrome tabs received the same event. The full live demonstration remains open. |
| 8 | Add other camera sources | **Partial.** Local device selection exists. Network cameras and recordings remain open. |
| 9 | Show trends and export reports | **Partial.** Analytics, CSV and PDF work. More analysis is planned. |
| 10 | Add advanced features | **Deferred.** Replay, heatmaps and external notifications can wait. |
| 11 | Verify the full system | **In progress.** Automated checks passed. Controlled live checks remain. |

**Next physical check, when you are ready.** Open [Guided check.cmd](../Guided%20check.cmd) in a safe indoor space. Test the helmet, vest and restricted area. You chose to do this later. The earlier live test could not confidently judge the equipment.

### Technical history

The Windows browser test server now uses the selector event loop to handle Chrome closing its connections. The final Phase 1 run logged all seven passes without a connection reset. This change only affects the automated test server.

The detailed notes below are in reverse date order. The first attempt to run the new checker stopped when Windows PowerShell treated a package tool's progress message as an error. The checker now uses each program's exit code. The complete rerun passed all seven steps, including the new database restart test.

## 23 December 2026 IST · Independent local build available for review

**Current status.** The P0 application paths run. The physical acceptance gate is open. Use [SafeSight.cmd](../SafeSight.cmd) for normal monitoring and [Guided check.cmd](../Guided%20check.cmd) for an isolated exercise. See [implementation](IMPLEMENTATION.md), [test commands](TESTING.md), [measured limits](MODEL_CARD.md) and [credits](EXTERNAL_RESOURCES.md).

- Implemented analytics, CSV and PDF reports, real timing and sample counts, explicit per-camera uncertainty, retries, fresh sessions after reconnect and timed safety rules. Fixed a temporary database lock at test cleanup and a redundant shutdown in the launch check. Added Windows launch, setup and guided test scripts. No unverified optional controls appear as working features.
- Final model-inclusive pytest run passed 8 tests. Seven ordinary tests passed with the real-model test skipped by default. Fixture coverage includes loss, recovery, release, stale revisions, failed evidence writes, ambiguity, edges, duplicate prevention and review after restart. Repeated real detections from separate public images raised one vest and one helmet case. The multiple-person repeat kept three IDs across 22 passes. Repeating a still cannot validate motion.
- Frontend typecheck, ESLint, Prettier check, 2 Vitest checks and production build passed. Two Chrome tests passed together after adding analytics and both download formats. Two tabs received a real model's validation-image entry event. A measured interval in that run was 112.6 ms from change timestamp to browser event. The real webcam and zone editor test passed separately before the final reconnect, visibility and reporting adjustments. The user deferred further physical testing. No subsequent live run was made.
- Ruff check and formatting passed. The Windows launcher check loaded the production page and health and setup endpoints, then exited once. SQLite integrity returned OK. The operator database contained zero accounts, sessions and incidents. The standalone model repeat used 200 images. Matched counts were 305/481 people, 160/294 hardhats, 51/179 missing hardhats, 216/340 vests and 48/130 missing vests. These results preclude unsupervised use.
- The first guided run hit a URL error, then the corrected window timed out waiting for Begin. No guided footage was captured. The new launcher waits for a click without a four-minute deadline. Its headless landing-screen check passed with capture stopped. No consent or successful scenario is inferred from a test prompt.
- **Next gate.** The user elected to run the guide later. Verify real hardhat and vest transitions, actual restricted entry and exit, two moving participants and a held helmet. Review unknowns and false alerts with independent labels, then improve recall and measure sustained rates. Other camera transports and P2 items remain deferred. The device and servers are stopped.

### Earlier development notes

## 23 December · Working review dashboard and model comparison

React editor supports image-aligned draggable polygons, insert/remove and numeric points, policy, enablement, priority, undo and removal. Added real WebSocket reconnection, opt-in notification sound, incident search, acknowledgements, evidence and review. Chrome dashboard CRUD, session and socket check passed. The GPU webcam run with all three graphs decoded 18 distinct 720p frames in 20 samples, with 9.9 capture fps, 4.7 analysis fps and two temporary tracks in a sample during other GPU work. All 28 sampled PPE observations were unknown. Drawing, saving and deleting a real-camera test polygon passed. No live PPE violation was established.

The first validation run exposed poor person detection. Compared three hashed exports over 200 public Ultralytics Construction-PPE validation images. Selected YOLOv8n Pose people, ND YOLO11s helmets and SafetyVision v2 vests. CUDA and CPU profiling confirmed all three providers on their respective runs. The separate validation-image test triggered a real detected floor point inside the test polygon. Two Chrome tabs received the alert, with one recorded event-to-browser interval of 29.6 ms. Evidence decoded, acknowledgement and review persisted through refresh. Windows logged one connection reset on browser teardown after success. This does not test actual controlled entry or measure physical-world accuracy.

## 23 December · Detector, tracking, zones and incident engine

Pinned SafetyVision v2 verified by hash, graph validation and embedded labels. Real CUDA and forced CPU traces confirmed their execution providers using blank input. New migration 002 covers zones, policy revisions, incidents, reviews, samples and durable change cursor. Added per-camera tracking, exact-frame JPEG evidence and three-state PPE. Real Chrome and webcam with CUDA again decoded 20 distinct images at 1280 × 720. One status sample showed capture and analysis 9.9 fps, inference 37.9 ms and frame age 110 ms, zero tracks. Both DirectShow 20 and 30 settings delivered 9.9 fps in short direct measurements. No claim of real-person scenario validation.

Windows sandbox blocked the asyncio loopback socket. Reran outside the sandbox, corrected a WebSocket fixture host mismatch. Five pytest checks passed, including fixture-based alert, evidence and restart review. Physical PPE evaluation remains open.

## 23 December 2026 IST · Pre-event build · Phases 1 and 2

Installed uv GPU and npm locks on A:. First backend pytest passed, including first-run account, login, CSRF and migration. Production React build passed. Torch 2.14.1+cu130 reported RTX 4060 Laptop GPU and CUDA 13.0. A CUDA 1024 × 1024 ones matrix product returned 1024 as expected.

Implemented authenticated single-owner camera capture, local registry, shared MJPEG preview, one-frame download, health, new sessions, retries and dashboard. Playwright initially matched a caption as well as the start button. Fixed the locator. **Before detection code**, real Chrome decoded 20 distinct images from 20 samples at 1280 × 720 via the React image element. Observed capture 9.9 fps, 32 ms age on one status sample, then confirmed Stopped. This is a connectivity check, not a throughput benchmark. Run with SS_CAMERA=1 and npm.cmd run test:e2e -- webcam in frontend after building. Browser tests use separate temporary databases.

**22 December 2026 IST · Independent pre-event development · Not a competition submission**

The user authorised immediate development for this separate build. Git branch `pre-event` began with a dated record of existing planning work. Python 3.12.16, npm dependencies and generated locks are on A:. The React production build succeeded. The technical references remain applicable. The scheduling notes below describe the original event plan.

## Historical Phase 0 planning work

- Inspected the initially empty `A:\hackanthin` workspace, Windows hardware, installed tools, camera device status, default Python packages, free storage and runtime CUDA status. [Detailed findings](ENVIRONMENT.md).
- Reviewed [competition timing and template](COMPETITION.md). Captured requirements, acceptance criteria, architecture, data model, interfaces, security, milestones, risks, model candidates, external credits, practical test scenarios and demonstration sequence. [Index](../README.md).
- Compared published model metadata, labels and interfaces. Checked published sizes and SHA-256 strings for four candidate files against the pinned Hub revision. No model bytes obtained or verified locally.

## Phase 0 inventory before development

| Area | Status |
|---|---|
| Implemented features | None. Documentation only. No Git initialization, source, script, app environment, lockfile, model or prototype. |
| Host | Windows 11 build 26300, i7-13620H, 16 GiB, RTX 4060 Laptop GPU 8,188 MiB, driver 592.00. A: 74.33 GiB free, C: 4.20 GiB free when sampled. UVC webcam listed OK, unopened. |
| Tools | Python 3.14.6 default, torch 2.11.0+cpu reports CUDA unavailable. Python 3.12 absent. uv 0.13.6, Node 24.19.0 LTS, npm 11.17.0, Git 2.51.0.windows.1 and FFmpeg 9.1 present. |
| Architecture decisions | One process owns capture, bounded latest-frame pipeline, reviewed ONNX candidate, ByteTrack per session, explicit unknown, normalized zones, durable episode and change history, protected snapshots, shared MJPEG and WebSocket with REST recovery. |
| Known bugs | No application exists to evaluate. Host concerns include crowded C:, low free RAM at inspection, duplicate global OpenCV variants, stale Anaconda registry entry, CPU-only global torch and global SQLite 3.50.4 WAL caveat. |
| Unresolved | Selection and kickoff authorisation, checkpoint permission/provenance, actual runtime compatibility, camera access and mode, labelled local examples, per-class vest accuracy and measured performance. All proposed defaults need calibration. |
| Tests | Hardware and package inventory only. No application, unit, integration, browser, webcam, CUDA execution, AI, accuracy or benchmark tests run. All 18 practical scenarios remain unrun. |

## Original Phase 0 to-do list (historical)

- Before the event, complete the registered team fields, record the video, place its accessible link on slide 8 and check the exported presentation PDF. Review any updated rules and clarify existing checkpoint eligibility. No portal action has been performed.
- At the organiser's actual start, initialise the repository, identify pre-existing planning work and implement Phase 1 from [the plan](PLAN.md). First milestone is a reproducible isolated environment, working migration, typed health response and accessible web shell with tests.
- Phases 2–7 build the verified camera-to-review path. Phases 8–10 extend sources, analytics and advanced features only after required gates. Reserve time for Phase 11 validation and honest reporting.
- For each session record date, phase, completed features, changed files, actual commands, results, failures, known bugs, unresolved decisions and next task. Preserve a clear separation between plans, mocked tests and real demonstrations.

## Phase 0 verification log

- PowerShell inventory commands and the existing Python runtime probe are recorded in [the environment assessment](ENVIRONMENT.md). Public documentation and read-only registry metadata informed proposed versions. No installer ran.
- Used an in-memory Markdown check with Python, markdown-it-py and Beautiful Soup. All 67 local links in 15 Markdown files resolved. The parser found 28 tables and four fenced Mermaid diagrams. Diagram blocks were checked structurally only. Visual rendering and external link availability were not comprehensively tested.
- Compared the supplied brief with the documents. Found all 37 HTTP and WebSocket method/path combinations, 12 required entities, 18 practical scenarios, all phase numbers and the eight submission slides. These are documentation coverage checks only.
- Confirmed no implementation files or Git repository in the project. The next code task remains Phase 1 at authorised kickoff.

## Round 1 preparation · 22 December 2026

The [editable eight-slide proposal](https://chatgpt.com/space/page_de94980e2aec819184c16fe17a2fd5ec) uses the supplied SCETATHON 2.0 template. The registered team name and ID are blank by request. Slide 8 awaits a recording. The [two-page rehearsal script](../output/pdf/SafeSight-AI-Round-1-Video-Script.pdf) targets 4 minutes 40 seconds. It is separate from the PDF that the portal requires.

Reviewed the saved slides and script pages visually. Verified all eight spoken sections against the saved speaker notes and checked the five reference link targets on slide 7. Timing is an estimate. No video was recorded or uploaded. No prototype, model run or submission occurred.

The [local review folder](../output/Round-1/) contains the editable PowerPoint, a slide PDF and a copy of the rehearsal script. The local PowerPoint uses the official template and the saved presentation content from revision 5. Microsoft PowerPoint opened all eight slides and generated the review PDF. The files are independent copies. After filling the team details and recording link, regenerate the slide PDF before submission.
