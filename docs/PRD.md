# SafeSight AI · Product requirements

**Phase 0 requirements • 22 December 2026**. The [current implementation map](IMPLEMENTATION.md) and [progress log](PROGRESS.md) describe verified features, open scenarios and remaining scope.

[SCETATHON 2.0](https://www.scetathon.com/problems) · AI for Humanity, Health, Safety & Accessibility · AH-04
**Real-Time Edge AI Industrial Safety and PPE Compliance Monitoring System**

## Purpose

A supervisor watching several feeds may miss a brief entry into a prohibited area or a worker without protective equipment. SafeSight AI should use existing cameras and local computing to flag observable events, retain timestamped evidence and support human decisions. PPE means personal protective equipment. Edge processing means the camera feed can stay on the site computer.

The first release is a decision-support prototype. No safety certification, continuous coverage guarantee, automated enforcement, machinery control, employee identification, individual productivity scoring or replacement of site procedures is implied. Human supervision remains essential. No paid service, cloud account, special edge board, container platform or internet connection during normal local monitoring is required.

## Users and tasks

| User | Needs and authority |
|---|---|
| Safety officer or authorised supervisor | Configure rules and zones for assigned cameras, monitor, acknowledge, review evidence, explain decisions and export permitted reports. |
| Factory, warehouse or construction manager | Understand incidents, blind spots and trends for assigned locations. Use supervisor permissions only if operationally authorised. |
| Monitoring personnel | See permitted live views and aggregate analytics. A viewer cannot change rules, review cases or fetch historical evidence. |
| Administrator | Enrol users and cameras, grant scope, configure models, thresholds, privacy and retention, investigate failures and perform supervisor tasks. |

Support factories, warehouses, construction sites and chemical facilities. Each site must validate the actual view and equipment. Helmet and high-visibility vest are the first PPE requirements. No claim of chemical-specific PPE coverage.

## Release decisions

| Priority | Outcome |
|---|---|
| P0 · Required demonstration | One real webcam, verified local PPE inference, person tracking, per-person helmet and vest assessment, polygon entry and exit, health, deduplicated incidents, protected timestamped snapshots, durable history and live dashboard alerts. Include minimal authenticated access, uncertainty and one review action to meet acceptance and privacy needs. |
| P1 · Product completeness | Full account administration and permissions, more sources, zone-specific PPE editing, richer camera diagnostics, review history, opt-in sound, analytics, performance views and exports. |
| P2 · After P0 verification | Clips, heatmaps, multi-camera throughput, privacy blur, optional MQTT, WebRTC publishing, further optimisation and curated feedback datasets. |

### Acceptance gates

All three challenge outcomes must be demonstrated together. The user requires both helmet and vest scenarios. A person-only run is a partial demonstration.

| ID | Required observable result | Evidence to keep during the sprint |
|---|---|---|
| A1 · Live detection | Show the actual webcam, real model and anonymous IDs. Demonstrate one compliant worker, missing helmet, missing vest and entry into a drawn restricted zone. Validate association with two people and one held helmet. | Model revision, labelled scenario sheet, hardware, settings, timestamps, measured rates, errors and uncertainty counts. |
| A2 · Evidence | Each confirmed episode has its own incident ID, explanation, timestamp and matching protected image. A continuing violation stays one event. Refresh and restart retain the incident and review history. | Compare camera, session, track, zone, category, UTC time, India display time and snapshot. Audit a review. |
| A3 · Notification | An open authorised dashboard receives a new event without polling or refresh. Show overlay, notification and incident panel. A second viewer sees the same incident. Recover gaps after reconnection without duplicate sound. | Compare decision, commit and browser receipt times. Target ≤1 second after confirmation. |

A failed snapshot, unverified model, missed alert or missing class remains a visible acceptance gap. Never substitute synthetic totals, test boxes, animations or prerecorded footage labelled as live.

## Primary workflow

1. Authenticate locally. Select an authorised camera or enrol the laptop camera with a location.
2. Test connection and check real negotiated resolution, frame rate, field of view and time of last valid frame. Confirm the required body parts and floor are visible.
3. Choose camera PPE defaults. On the preview draw and name a restricted polygon. Set colour, enablement, priority and any zone policy. Save a versioned rule set.
4. Start monitoring. Show capture health, AI readiness and alert connection separately. The backend continues processing after the browser closes.
5. Follow a temporary worker across frames. Show per-item evidence or uncertainty and the applicable zones. Alert immediately for reliable intrusion and after configured persistence for PPE.
6. Open the incident, verify the image and explanation, acknowledge receipt, record a review and later resolve on reliable clearance or explicit authorised action.
7. Inspect trends and export permitted findings. Stop monitoring and release the source. Apply retention and record important changes.

## Functional requirements

### R1 · Camera management and health

- Add, edit, select, test, enable, disable, start, stop and remove a camera. Record name, physical location, source type, requested resolution and FPS. Distinguish requested and actual values. Repeated start must never open a second handle.
- Default to local webcam index 0. Extend to USB, RTSP CCTV, HTTP MJPEG, authorised mobile IP streams on the local network and validated MP4, AVI and MOV recordings. Label playback, preserve media time and distinguish EOF from disconnection. WebRTC mobile publishing is future scope.
- Show connecting, monitoring, stopped and reconnecting separately from healthy, degraded and offline. Include last successful frame, reason and retry state. Detect invalid, stale or frozen frames, darkness, overexposure, blur and likely lens blockage. Calibrate thresholds using real examples. Distinguish a quiet scene from a repeated frame.
- Reconnect live sources with bounded backoff. On loss stop new safety claims, expire stale overlay data, interrupt the tracking session and keep unresolved cases available. Never infer compliance from a degraded feed.

### R2 · AI and attribution to workers

- Use a reviewed, configurable local detector and record model version, supported classes, device, confidence, original-frame coordinates and time. No silent artifact acquisition. Show unavailable, limited person-only, CPU fallback and full PPE states distinctly.
- Scope ByteTrack identities to camera and session. No biometric identity or tracking across sessions. Handle movement, crowding, track reset, brief occlusion, entry, exit and reconnection.
- Associate each item to at most one worker using region, overlap, containment, confidence, competing matches and temporal consistency. A helmet on a table or in a hand cannot prove it is worn. Cropping, disagreement, missing boxes and unsupported classes must remain uncertain.
- For each required item report **COMPLIANT** for sufficient worn evidence, **VIOLATION** for sufficiently supported absence, or **UNKNOWN** with a reason. Prefer an explicit negative class. A missed detection alone never proves absence. Track unrequired items as outside the rule, excluded from calculations. Gloves, goggles and boots and their negative classes require separate validation.

### R3 · Zones and rules

- Create, name, colour, enable, disable, move points, insert points, edit and delete polygons. Provide undo, save and discard. Allow camera defaults, a restricted flag, zone-specific requirements and priority. Reject invalid geometry with a helpful explanation.
- Save normalized coordinates in [0,1] against the unpadded source. Preserve alignment on resize, letterboxing, zoom, full screen and resolution changes. Require recalibration after the camera viewpoint changes.
- Use the worker box's bottom centre as a floor approximation. A reliable inside observation triggers immediate entry. Truncated feet or uncertain boundary contact must be identifiable. Apply [the overlap and boundary rules](ARCHITECTURE.md) consistently. One camera's geometry never transfers automatically to another.

### R4 · Incidents and attention

- Track NORMAL, PENDING, ACTIVE, REVIEW_REQUIRED and RESOLVED. Use elapsed time and unique episode identities. Separate loss of visibility, tracking failure and camera outage from reliable clearance. Support configured confirmation and cooldown without suppressing a genuinely new incident.
- Persist identity, category, severity, confidence, reason, applicable model and rule versions, observation and resolution times, evidence status, acknowledgement and review history. Save a protected snapshot of the confirming observation. Show storage failure explicitly.
- Use deterministic explanations. Describe the temporary worker, camera or zone, relevant obligation, evidence, duration and decision time. Use no external language model. Priority is a configurable operational ranking from Low to Critical. Document the contributing rule, duration, simultaneous violations and zone priority. Never label it accident probability.
- WebSocket alerts update the panel, overlay and dashboard. Browser audio requires user enablement and offers mute. Acknowledge without losing the incident. Reconnect with bounded retries and restore missed events through REST. Optional broker integration must be independent of local alerts.
- Separate review feedback into confirmed violation, false positive, incorrect association, insufficient visibility and duplicate. Record reviewer, time, notes and prior decisions. Acknowledgement, human judgement and physical clearance are distinct. Do not auto-train from feedback.

### R5 · Evidence and privacy

Restrict all streams, exports and evidence by role and camera scope. Store files locally outside public paths. Provide configurable expiry, authorised deletion, audit and optional face blurring before storage. If required privacy processing fails, block unsafe evidence and show failure. Do not store every frame. Optional replay uses a bounded compressed or sampled buffer for approximately five seconds before and five after confirmation. Indicate partial clips and prioritize the snapshot.

## Interface specification

Use a restrained dark navy and charcoal workspace with blue actions, green verified compliance, amber uncertainty and red critical violations. Pair every colour with text and an icon. Use readable type, consistent spacing, keyboard focus, accessible contrast, reduced motion, a collapsible sidebar and a top bar with location, time and connection status. Give the live image priority on a laptop. Stack details below it on narrow screens. Never obscure a worker with the alert panel. No emoji navigation or inactive placeholder controls.

| Page | Required content and actions |
|---|---|
| Login | Validated credentials, progress, safe error text, throttling feedback, expiration and logout. |
| Dashboard | Total and online cameras, active workers and violations, today's system confirmations, pending reviews, known compliance and unknown counts, preview, recent alerts, health, hourly graph and measured system performance. |
| Live monitoring | Camera selector, one annotated feed initially, later supported grids, overlays with track and PPE text, zones, full screen, start/stop, manual snapshot, health, frame age, FPS, inference latency, alert panel and sound toggle. |
| Cameras | Searchable cards or table, add wizard, test result, source settings, actual resolution, errors, connection and monitoring controls, edit and removal with history preservation. |
| Zones | Real preview, polygon tools, visible point handles and keyboard alternative, zone list, rule editor, unsaved changes warning, save and discard. |
| Incident center | Searchable paged timeline, date, camera, zone, severity, category and review filters, explanation, authorised snapshot and optional clip, acknowledge, confirm, reject with reason, notes and history. |
| Analytics | Day and week trends, category, camera and zone breakdowns, compliance and unknowns, reviewed false alerts, time to resolution, measured detection performance and optional per-camera heatmap. |
| Reports | Date, camera and zone filters, summary, PDF or CSV, generation time, applied timezone and optional authorised images. Protect exported data. |
| Settings | Confidence, quality and timing thresholds, inference size, model/device state, CPU and GPU information, camera defaults, sound, users, retention, privacy, diagnostics and optional broker settings. |

Every page needs loading, empty, permission-denied, offline, degraded and error states as applicable. Show last successful update for stale values. Distinguish a zero value from unavailable data. Disable unsupported actions with a reason or hide them. Provide actionable retry when recovery is possible.

## Metrics and targets

Use UTC internally and Asia/Kolkata by default for display and calendar filters. Date ranges include their first instant and exclude the next boundary. Display denominators, timeframe, source scope and missing coverage. Proposed counting conventions follow.

| Measure | Definition |
|---|---|
| Cameras and workers | Total counts accessible non-archived cameras. Online counts connected sources with fresh valid frames including separately labelled degraded views. Workers count fresh confirmed tracks by camera and session, never unique employees across time or cameras. |
| Active, today and pending | Count distinct active episodes, distinct episodes first confirmed today and unresolved review tasks respectively. Show review-required cases separately from active. Distinguish system confirmation from human validation. |
| Compliance | Sample once per second per visible track and required PPE item after rule merging. Compliance = 100 × compliant / (compliant + violation). Report unknown counts and share of all eligible samples separately. With zero known samples display unavailable. Report camera-blind time separately, without inventing workers. |
| Trends and distribution | Group unique confirmed incident IDs by first confirmation hour, day or ISO week and by camera, primary zone or category. Include a no-zone group. Show whether human-rejected cases are filtered. |
| Review outcomes | Count latest human disposition per reviewed incident. False-alert fraction = false-positive dispositions / reviewed incidents. Show duplicates and association errors separately. This differs from test-set false positive rate. |
| Resolution | Median and p95 of resolved time minus confirmation time for resolved cases only. Report open count and separate administrative closure. |
| Heatmap | Count one confirmed and human-validated location per incident per camera and view revision. Label raw counts. Do not imply exposure-adjusted risk. |
| Runtime and accuracy | Show measured capture, analysis and display FPS, inference time, frame age, drops, process memory, available CPU/GPU usage, camera uptime and alert delay. Accuracy needs independent labels. See [measurement plan](TESTING.md). |

At 1280 × 720 requested capture for one camera, target ≥10 AI frames/s, 15–20 displayed frames/s where feasible, processing under 300 ms and delivery within one second of confirmation. Benchmark and disclose percentiles and exceptions. Distinguish confirmation duration from notification latency. No measured result exists yet.

## Delivery and constraints

Use the [architecture](ARCHITECTURE.md), [data plan](DATABASE.md), [API](API.md), [security controls](SECURITY.md) and [test scenarios](TESTING.md) as the detailed requirements for engineering. Keep the stack local and reproducible on Windows. No Supabase, AWS, Firebase, Docker, Kubernetes, MQTT broker, external AI service or dedicated hardware dependency for core operation. Follow the [sprint plan](PLAN.md) and [competition checklist](COMPETITION.md). Verify P0 before substantial P2 work. Record partial results and unresolved limitations honestly.
