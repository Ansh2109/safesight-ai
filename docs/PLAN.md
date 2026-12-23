# Milestones and engineering risks

This is the Phase 0 plan. The separate pre-event build now has working code. See [actual progress](PROGRESS.md) and [scope](IMPLEMENTATION.md) before continuing.

**Planning estimate.** Hours below are relative to the official start. A complete production platform is beyond a 24-hour student sprint. The first goal is a defensible end-to-end demonstration of A1–A3. Preserve the full roadmap and report the exact subset delivered.

## Before the build

Phase 0 covers the environment, competition requirements, product design, dependency research, model options, diagrams, risks, milestones and verification plan. Prepare the idea presentation and clarify checkpoint eligibility. Plan access to a helmet, reflective vest, well-lit harmless demo area and consenting participants. Do not create implementation artifacts.

## During the 24 hours

Suggested team responsibilities are camera and inference, backend and safety data, frontend and zones, plus validation and presentation if enough members are available. With three members, share testing and pitch duties. Integrate early using contracts from [API](API.md). Estimate assumes coordinated work by the team, with frequent commits and testable handoffs.

| Elapsed | Phase and intended result | Exit check |
|---|---|---|
| H0–2 | 1 · Initialise Git, preserve prior-planning attribution, resolve environments and model eligibility. Start local API, migration, minimal session protection and React shell. | Clean health response, browser connection, database reopen and initial tests. Confirm potential model path early. |
| H2–4 | 2 · Implement one webcam, health, single-slot buffer, shared MJPEG and start/stop. | Real live view, repeat start and release, reconnect and two viewers. |
| H4–7 | 3 · Inspect the approved artifact, load once, map outputs, draw boxes and profile target device and CPU. | Log model identity, actual boxes, source coordinates and preliminary performance. Explicitly report any missing category. |
| H7–9 | 4 · Per-session ByteTrack, region matching and three-state PPE. | Verify held helmet, two people, crop, conflict and explicit absence. |
| H9–11 | 5 · Polygon editor, normalized coordinates, save and restricted entry. | Test resize, boundary, overlap, entry and exit on the real view. |
| H11–14 | 6 · State transitions, incident database, exact snapshot, acknowledgement and basic human review. | Simulate timer gaps and storage failure. Restart with evidence and review intact. Show the strongest working path at midpoint. |
| H14–17 | 7 · Alerts, live status, camera health, recovery and real dashboard totals. | A1–A3 together. Verify refresh, two viewers, alert timing and duplicate suppression. |
| H17–19 | Fix P0 gaps first. If verified, select a small Phase 8 or 9 improvement such as recorded input or a scoped CSV. | Repeat the entire acceptance path. Revert scope additions if they threaten the demonstration. |
| H19–22 | 11 · Feature freeze, real validation, permission and failure checks, measured benchmarks and defect correction. | Written results and limitations. Clean startup, offline operation and backup plan. |
| H22–24 | 11 · Rehearse, finalise credits, source, README and pitch. Submit ahead of the announced deadline. | Reproduce the live path, check access, history and submission receipt. |

Suggested checkpoint at H4 if model rights or availability remain unresolved. Continue camera, data and zone work with explicitly limited capabilities while seeking a cleared model. Review P0 again at H12 and H17. Cut clips, grids, dashboards beyond essential live data, integrations and reports before cutting the three outcomes. No claim of P0 completion without both PPE scenarios.

## Remaining roadmap

- **Phase 8** adds USB selection, RTSP, HTTP mobile sources, recorded media, input validation and individual integration logs. Gate on real available devices, bounded disconnect handling and credential safety.
- **Phase 9** adds trends, review quality, counts, PDF, CSV, risk settings and eventually one-camera heatmaps. Reconcile aggregates against a known incident ledger and permission filters.
- **Phase 10** adds capped replay, optional privacy processing, optional authenticated MQTT, benchmarking and later multi-camera scheduling and WebRTC. Document broker authentication, scoped topics, payload version, duplicate handling and outage behaviour before enabling MQTT. Verify local monitoring without a broker.
- **Phase 11** repeats after each scope increase. Retest hardware and offline recovery. Record production-readiness gaps separately. After the cutoff keep any subsequent work separate from the submitted snapshot and follow organiser instructions.

## Risk register

| Risk / early signal | Mitigation and honest fallback |
|---|---|
| Build eligibility unclear or schedule changes | Check official instructions before creating files for implementation. Keep dated prior-design documents and genuine incremental commits. |
| Unclear checkpoint rights, unknown provenance or file mismatch | Review before use. Reject untrusted files. Compare approved alternative or train only when authorised. A person-only demo leaves PPE incomplete. |
| Weak vest recall, PPE held in hand or overlapping people | Test missing vest first, review errors and tune on calibration only. Require local attribution. Report unknowns and misses. |
| C: or system memory runs low | Use A: for caches and large files, close unused programs, cap buffers, stop replay, monitor free space and protect incident writes. |
| CUDA failure, high latency or sustained throttling | Verify cu130 runtime and actual provider. Try batch one, reduce sample rate, compare an approved nano model or CPU, disclose measured trade-offs. |
| Webcam denied, occupied or disconnected | Check Windows privacy and other apps, one owner, retry and re-establish session. Clearly label any recorded fallback. |
| Bad view, stale camera or polygon drift | Calibrate on actual view, invalidate on crop changes, expose age, mark unknown and retest entry. |
| Alert flood or missed WebSocket update | Unique open-episode constraint, time-based rules, durable cursor recovery and client revision checks. |
| Disk or SQLite failure during confirmation | Reserve space, bounded retry, explicit degraded alert, pending media reconciliation, test restart. |
| Private data exposure or unsafe network source | Apply [security checks](SECURITY.md). Leave uploads and network sources disabled until controlled. |
| Time pressure or unreliable event internet | Prioritize small verified vertical steps, dependency acquisition early in authorised time and an offline rehearsal. Preserve validation time and do not simulate completion. |
