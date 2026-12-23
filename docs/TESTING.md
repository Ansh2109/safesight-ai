# Acceptance and measurement plan

**23 December 2026 · Independent pre-event results**. See [progress](PROGRESS.md) for observed counts and [model card](MODEL_CARD.md) for accuracy limits. The original scenarios below remain acceptance targets. Only tests explicitly recorded in progress have been executed. The guided physical check remains open by user choice.

## Reproduce from this Windows project folder

Run one launcher at a time with the guided test closed. The normal operator database is separate. The logs are on A: under the project cache.

| Launcher | Inputs | Log |
|---|---|---|
| [Phase 2](../Phase%202%20check.cmd) | Webcam after confirmation, two independent Chrome contexts, no AI or automatic snapshots | `.cache/phase2-check.log` |
| [Phase 3](../Phase%203%20check.cmd) | Three verified local models, forced CPU, CUDA, the cached labelled archive, no webcam | `.cache/phase3-check.log` |
| [Phase 4](../Phase%204%20check.cmd) | Controlled geometry, installed ByteTrack, public PPE images and a public video | `.cache/phase4-check.log` |
| [Phase 5](../Phase%205%20check.cmd) | Boundary, aspect ratio, overlap, recorded crossing and offline Chrome editor | `.cache/phase5-check.log` |
| [Phase 6](../Phase%206%20check.cmd) | Timers, deduplication, storage errors, permissions, old database upgrade, Chrome review using real detections on public images | `.cache/phase6-check.log` |
| [Phase 7](../Phase%207%20check.cmd) | Alert unit checks, build, dashboard, audio controls, recovery and evidence across three Chrome tabs | `.cache/phase7-check.log` |
| [Phase 8](../Phase%208%20check.cmd) | FFmpeg and FFprobe on PATH, cached street clip and models. Local RTSP and MJPEG tests plus Chrome import, review and reporting | `.cache/phase8-check.log` |

The Phase 4–8 launchers keep the webcam off. They require local files already cached on this laptop. On another machine, review [source and attribution](EXTERNAL_RESOURCES.md) first. The public street clip belongs at `.cache/street.webm`. [The motion test](../backend/tests/test_motion.py) verifies SHA-256 before decoding. It samples every third frame through frame 108 and uses media time. A narrow test strip was chosen on the same clip. The first sample may be uncertain. A clear outside reading, entry, one saved case and a sustained exit are required. This checks integration on recorded movement. It cannot establish industrial safety, identity accuracy, or a physical floor boundary. The timed tests with deliberate inputs stay in scratch databases.

Phase 3 writes `.cache/ppe-val-sensitive.json` with matched public source coordinates, thresholds, timings and counts for both settings. The original archive and pinned hashes are listed in [credits](EXTERNAL_RESOURCES.md). To reproduce the threshold sweep on training data run `& $Python evaluate.py --split train --stride 4` in backend after sourcing the environment. The optional live test below measures capture to annotated JPEG time, excluding browser transport. It collects distinct processed frame IDs to avoid counting duplicate status samples.

The two-viewer preview test creates separate signed-in Chrome contexts. A repeated start must reuse the same monitoring session. An attempt to change modes during capture must return 409. Closing one browser must leave the other receiving new frames. After stop, a snapshot request must return 409. A second start must have a fresh session ID and display changing frames again. The test also checks connection counts across the zone editor, camera list and live dashboard. The separate GPU test checks the same navigation with live analysis enabled.

For Phase 1 alone, close the guided check and double-click [Phase 1 check.cmd](../Phase%201%20check.cmd). It runs the [seven checks](PROGRESS.md) in order, rebuilds the frontend, creates separate test accounts and starts a temporary local server on port 8019. It leaves the webcam off. If a step fails, see `.cache\phase1-check.log` before rerunning. For a terminal run without the pause, use `& '.\Phase 1 check.cmd' --no-pause`.

Use a local PowerShell console. The tests create temporary databases and never require the operator's password. A blocked loopback socket can stall Windows asyncio in a restricted sandbox.

```powershell
. .\scripts\env.ps1
Push-Location backend
& $Python -m ruff check .
& $Python -m ruff format --check .
& $Python -m pytest -q tests
& $Python -m app.inference
Pop-Location
Push-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run format:check
npm.cmd run test:unit
npm.cmd run build
npm.cmd run test:e2e -- dashboard
Pop-Location
.\scripts\start.ps1 -Check
```

Optional real inputs follow. The dataset commands expect the local November 2026 archive at `.cache\construction-ppe.zip`. Different releases may have different splits. The webcam test starts the real device and can save local incident evidence in `.cache\temp\browser-*`. It expects this GPU. Stop other camera users first.

```powershell
. .\scripts\env.ps1
$env:SS_DATASET='1'
$env:SS_MOTION='1'
Push-Location backend
& $Python evaluate.py
& $Python -m pytest -q -s tests
Pop-Location
Push-Location frontend
npm.cmd run test:e2e -- evidence recording
$env:SS_CAMERA='1'
$env:SS_ANALYSIS='1'
npm.cmd run test:e2e -- preview webcam
Pop-Location
Remove-Item Env:SS_CAMERA,Env:SS_ANALYSIS,Env:SS_DATASET,Env:SS_MOTION
```

In the [recording test](../frontend/e2e/recording.spec.ts) a seven-second copy uses a large test polygon. People already inside can trigger immediate entries at 0.0 seconds. Assert media positions, stored evidence, no active cases after playback, and unchanged real-time analytics and CSV. These counts solely check data flow. The [input tests](../backend/tests/test_inputs.py) exercise temporary MP4, MOV and AVI files, validation, local H.264 over RTSP/TCP and multipart MJPEG disconnection and recovery. Only test fixtures permit loopback camera addresses. No personal camera URL or credentials are required.

For a physical source check on an authorised camera, register a separate alias, then **Test**, **Open monitor** and **Preview only**. Check that the correct image changes and the displayed resolution makes sense. Interrupt only the test stream. Verify that the old image clears and a new session starts on reconnect. Stop and confirm camera release. Repeat for your own USB, RTSP and mobile hardware as available. Never publish the endpoint, login or pictures.

For physical scenarios use the [guided launcher](../Guided%20check.cmd). Check the real clothing at each stage. Test a held helmet and select the extra walking stage when two consenting people are available. Never remove equipment where it is required. Keep consent, lighting, distance, evidence quality and errors local. Each stage records aggregate readings in `observations.json` including temporary track numbers, uncertain floor readings and frames with multiple people. The completed run writes case references in `incidents.json`. Compare them with the actual exercise. Do not count the prompts themselves as ground truth.

## Automated layers after kickoff

| Layer | Coverage | Evidence and limits |
|---|---|---|
| Python unit tests | Source-specific validation, class aliases and collisions, clipping, containment, coordinate round trips, geometry, assignment ties, occlusion, overlapping zones, cooldowns, incident clocks, tracking reset, quality thresholds, explanations and risk | Synthetic boxes and a controlled clock prove logic only. Include exact duration, edge, zero-area and long-gap boundaries. |
| Python integration | Mock capture and detector, real temporary SQLite and private evidence directory, Alembic, start/stop races, cancellation, thread cleanup, writes, forced failure, restart, filters, role scope, expiry, validation and WebSocket replay | Use pytest, HTTPX, an ASGI lifespan and socket-capable test client. Assert API and file outcomes. No real AI claims. |
| Frontend | Forms, empty, denied, degraded and disconnected states, polygon edits and transforms, alert deduplication, recovery, mute, review, metrics and labelled buttons | Vitest and React Testing Library with explicit fixtures. Use Playwright for canvas layout and browser behaviour. |
| End to end | Login through live view, zone save, confirmation, evidence review, refresh, logout and two viewers | Label tests using a fixture API or recorded media. Run additional tests on the real local backend, pinned model and camera. |
| Hardware | Laptop webcam, GPU and forced CPU, file playback, USB and permitted network sources when available | Record device, model digest, thresholds, source description, actual resolution and observed failures. Missing hardware means blocked or untested. |

## Practical scenarios

Use consenting volunteers in a controlled, harmless area. Use a virtual boundary away from actual hazards. Never remove required PPE in a working hazardous area. Label all conditions independently of AI output.

| ID | Exercise | Observable acceptance result |
|---|---|---|
| 01 | One worker wearing helmet and vest | Both supported items show compliant with clear evidence. No incident. |
| 02 | Visible bare head with vest | Correct worker, explicit negative, confirmation after configured elapsed time, one explained missing-helmet snapshot and alert. |
| 03 | Helmet and clearly visible torso without vest | Missing vest detected and attributed independently. A miss counts against recall. No inferred negative from absent boxes. |
| 04 | Two workers with different equipment approaching and crossing | Assignments stay with their worker. Ambiguous moments are unknown. Log swaps and duplicate cases. |
| 05 | Helmet held or on a table | The helmet never certifies the head. A visible negative may confirm, otherwise unknown. |
| 06 | Reliable entry into a restricted polygon | First inside observation triggers once, independent of PPE timer. Verify normalized point and zone after resizing. |
| 07 | Exit, remain outside then re-enter | Reliable exit clears after configured interval. New entry gets a new incident. Edge jitter alone produces no duplicate. |
| 08 | Hide head or feet and briefly obscure the worker | Only supported visible aspects are evaluated. No automatic resolution on disappearance. |
| 09 | Cover lens, dim, overexpose, defocus and freeze input | Detect unhealthy conditions. Stop safety claims on unreliable data. Compare a real static scene as a control. |
| 10 | Disconnect and recover camera | Last good time, offline fault and capped retries. New session and tracking state on recovery. No stale incident clearance. |
| 11 | Keep the same breach in view | One incident sequence and one initial alert despite many frames. Verify acknowledgement and cooldown separately. |
| 12 | Refresh then restart with existing cases | Snapshot, times, disposition and notes persist. Interrupted open incidents need review. |
| 13 | Two viewers and one socket outage | One camera owner, one model session and shared JPEG encoding. Both clients converge through REST. No duplicate toasts on replay. |
| 14 | Missing, mismatched or unsupported model | Block unverified files before loading. Honest unavailable or limited state. No download or simulated PPE. |
| 15 | Force CPU, then simulate GPU failure separately | Report device and degraded rate. Confirm correct inference on CPU, measure timings and record any missed targets. |
| 16 | Approved recorded MP4, AVI and MOV plus corrupt input | Report actual codec support. Respect playback time, handle EOF, reject corrupt files gracefully. |
| 17 | Approved mobile IP camera if available | Real connection, credential redaction, retry and shutdown. If absent, record untested. |
| 18 | Authorised CCTV RTSP if available | Verify source restriction, recovery after network loss, decoder release and history. If absent, record untested. |

Also test a busy camera, duplicate start requests, rules revised during monitoring, two overlapping polygons, full screen at different aspect ratios, an expired session midstream, viewing a different camera's evidence, failed disk write, locked database, malformed upload, long-running slow viewer, clock change and a browser closed for several minutes. Inject faults only in a disposable test environment with bounded quotas.

## Accuracy protocol

1. Freeze an evaluation manifest with consent, source, viewpoint, clip duration, lighting, scale, split and annotation version. Keep related footage in one split. Choose representative positive, negative and ambiguous scenes. Count independent clips and workers. Keep a held-out session unseen during tuning.
2. Annotate worker boxes and relationships, worn, missing and unobservable regions, anonymous ground-truth track, entry/exit times and applicable policy. Have a second reviewer reconcile disputed labels. Include ordinary motion with no event. Artificial boxes cannot substitute for footage.
3. For object scores use class-specific one-to-one matches at a declared overlap threshold, initially IoU ≥0.5. Report precision and recall separately for person, helmet, no helmet, vest and no vest. Separately score worker attribution and track swaps.
4. For incident scores, define a true episode using the annotated policy and confirmation duration. Match at most one alert by camera, correct ground-truth worker, category, applicable zone and overlapping time interval with a declared tolerance, initially ±1 second. Map temporary tracks to ground truth by spatial and temporal overlap. Extra alerts are false positives. An unalerted eligible episode, even with unknown predictions, is a miss.
5. Precision = TP / (TP + FP). Recall = TP / (TP + FN). Missed violations = FN. Report false alerts per healthy camera-hour. For a true false-positive rate, predefine non-overlapping, clearly labelled one-second worker-rule windows. On eligible negative windows report FP / (FP + TN), counting at most one false decision per window. Report unknown and excluded coverage separately. Do not mix episode counts with window counts. A zero denominator is unavailable.
6. Publish raw counts with each rate, per-class and per-condition results, unknown share, blind time, model and settings. Agree on performance acceptance thresholds before viewing held-out results. A single successful live example establishes feasibility only.

## Reproducible performance run

Proposed protocol after functional checks. Plug into power, record power mode, driver, free memory, build commit and runtime versions. Fix 720p request, model and settings. Record negotiated dimensions. Warm up 30 seconds. Measure three five-minute runs per feasible configuration using the same labelled clip for comparisons. Repeat live with one then two viewers, network disabled for local monitoring, and a forced CPU pass. Record cold-start time separately. If shortened for the sprint, state actual sample size.

| Measure | Collection and target |
|---|---|
| Capture, inference, display | Unique valid captures, completed analyses and actual unique browser frames per elapsed second respectively. Instrument browser receipt or verify with visible sequence and time markers. Encoder FPS alone is insufficient. Target ≥10 AI FPS, 15–20 display FPS where achievable. |
| Time | Use monotonic stage clocks. Synchronize GPU timing when necessary. Record mean inference, p50/p95 frame age at inference start and capture-to-decision latency. Test processing under 300 ms separately from rule dwell. |
| Alert | Record first reliable observation, confirmation, commit, socket receipt and UI render. On one host calibrate time origins or bound clock error with timestamped client acknowledgements. Never subtract unrelated monotonic clocks. Target ≤1 s confirmation to visible alert. Report p50, p95, maximum and misses. |
| Utilisation | Sample process RAM, CPU, GPU utilization and VRAM where available. Record peak buffers, sequence gaps, reason for drops, reconnects and healthy time divided by scheduled monitoring time. Check for growth over time. |

## Run record

For each test preserve date, commit, operator, test layer, real or mocked components, model digest, rule revision, source, steps, expected and observed result, counts, timing, protected evidence reference and outcome. Use pass, fail, blocked or unrun. Only aggregate results and sanitised diagnostics belong in Git. See [future test commands](../AGENTS.md).
