# How one camera becomes a reviewable alert

**Reference architecture.** The [pre-event implementation map](IMPLEMENTATION.md) distinguishes working paths from design targets. One local backend owns the hardware. A browser can close without ending monitoring. A second viewer shares the existing capture, analysis and encoding.

The [implemented input layer](IMPLEMENTATION.md) includes webcams, explicitly registered HTTP MJPEG and RTSP H.264 streams, and private local recordings. Only real-time sources retry on disconnect. Playback position drives episode timers in file sessions. Live sources suppress identical buffers. Both use the same tracker, geometry checks and incident storage. [Workstation limits](SECURITY.md) apply.

## System flow

```mermaid
flowchart TD
    S[Webcam or authorised source] --> M[Camera manager and capture worker]
    M --> B[Latest frame slot]
    B --> Q[Freshness and quality]
    Q -->|Reliable| D[Preprocessing and YOLO inference]
    D --> T[Per-session ByteTrack]
    T --> A[PPE association and zone membership]
    A --> R[Rules and priority]
    Q -->|Degraded or offline| H[Health and uncertainty]
    H --> I[Incident manager]
    R --> I
    I --> W[Durable incident writer]
    W --> F[Protected snapshot store]
    W --> DB[(SQLite and event log)]
    DB --> E[WebSocket dispatcher]
    E --> UI[React dashboard]
    UI -->|REST controls and recovery| API[FastAPI services]
    API --> M
    API --> DB
    B --> V[Renderer and JPEG encoder]
    R --> V
    H --> V
    I --> V
    V -->|Shared authenticated MJPEG| UI
```

The hot path processes frames in memory. The durable path stores significant changes. The rendering path serves viewers. MJPEG sends a sequence of JPEG images over one HTTP response. WebSockets carry small status and incident messages independently.

## Components and ownership

| Component | Responsibility and boundary |
|---|---|
| FastAPI lifespan and camera manager | One Uvicorn process, no automatic reload during camera operation. Hold a per-source lock and OS-level single-instance guard. Serialise start/test/stop, reject another owner, report state and release all handles. No capture in request handlers. |
| Camera adapters | WebcamSource for device index, RTSPSource for approved CCTV, MobileIPCameraSource for authorised HTTP MJPEG, VideoFileSource for validated local files. Share open, start, read, stop, reconnect, close, test_connection, get_status, get_resolution, get_fps and get_latest_frame semantics. Tests on an active camera reuse a fresh frame. |
| Capture and health | Own blocking reads on a dedicated thread with open/read timeouts where supported. Isolate uninterruptible network decoders in a stoppable process if necessary. Validate frame dimensions, age, sequence, empty data, brightness, sharpness and freeze indicators. Expose reason, last success and quality state. |
| Latest frame | Replace a single immutable frame reference under a short lock. Consume each sequence at most once per worker. Count skipped sequences. Slow inference receives the newest available frame. Never queue all video. |
| Detector adapter | One long-lived model session per worker, initially one worker. Validate registry, warm up, preprocess, infer, postprocess, convert to original pixels. Return canonical class, confidence and box, never a safety verdict. A later separate person adapter must use the identical frame and geometry. |
| Tracking and safety | Track persons only with [ByteTrack](https://docs.ultralytics.com/modes/track/). Keep low-confidence recovery distinct from evidence thresholds. Reset on new sessions. Isolate PPE matching, geometry, configured policy, priority and incident transitions from runtime-specific objects. |
| Evidence and repositories | Snapshot from the exact confirming frame. SQLAlchemy repositories handle transactions, append history and expose filtered queries. API routes never write raw SQL or arbitrary file paths. |
| Events and presentation | Dispatch committed events asynchronously. Each authenticated viewer reads the latest JPEG and a bounded queue of events. Disconnect slow clients with a recoverable cursor. React Query owns API state. WebSocket events invalidate or update it by ID and revision. |
| UI | React Router for pages, Konva for calibrated polygon editing, Hook Form and Zod for forms, Recharts for historical data. Server enforces security and rules. Never recalculate safety in JavaScript. |

Each frame carries camera ID, session ID, increasing sequence, source size, captured UTC, monotonic capture time and optional media position. Each analysis adds model and rule versions, geometry transform, quality, detections, track IDs and stage timings. Reject old-session, duplicate or out-of-order results.

A 1280 × 720 three-channel byte frame occupies about 2.64 MiB. A raw 10-second buffer at 20 FPS would cost about 527 MiB before copies. Start with latest-frame slots and bounded in-flight snapshots. Cap pending evidence by bytes and item count. A saturated evidence writer raises a fault and preserves incident metadata where possible. Never overwrite confirmed work silently.

### Rendering and supervision

Encode once per camera outside the event loop. Keep one current JPEG, no growing viewer backlog. Draw detection boxes only on their matching image. Prefer a lower annotated rate to misplaced boxes. A faster unannotated preview may show static zones and an explicit analysis-age badge between results. Measure unique displayed frames and annotated frames separately. Do not inflate FPS by retransmitting the same image.

Watch timestamps even when a read hangs. A failed source enters retry with jitter and a capped delay, for example 1, 2, 4, 8 seconds up to 30. A file ends at EOF. On disconnect, terminate the session, clear buffers and disallow stale results. On recovery create a fresh session. Stop by cancelling retries, stopping reads, releasing handles, draining or recording pending writes, closing streams and joining workers with timeouts. On restart reconcile incomplete media and interrupted sessions before starting requested monitoring.

## Spatial and temporal decisions

### Worker association

1. Normalize detections, reject malformed boxes and locate the visible head and torso within each tracked person. Treat simple body proportions as adjustable hypotheses. Tilting, bending, body cropping and perspective change them.
2. Score candidate pairs with item containment, region overlap, confidence, relative centre and short-term consistency. A small helmet inside a large person box can have low intersection-over-union. Use the fraction of the item inside the relevant body region as additional evidence.
3. Assign each item to at most one plausible worker. Choose a one-to-one matching per item type with an option to leave items unmatched. Discard low scores and near ties. Reconcile worn and missing evidence per worker. A negative class drawn around a full person must be matched to that person before a visibility check.
4. Require reliable visible body regions and positive evidence of wear or absence. Conflict, weak evidence, a helmet in a hand, an unsupported class or an obscured torso alone gives UNKNOWN. Never transfer one worker's decision to a neighbour. Expire evidence on a tracking gap.

### Zone coordinates

Store source-relative vertices. In an 800 × 600 preview of 1280 × 720 video the content is 800 × 450 with 75 pixels of padding above and below. A click at (400,300) means (0.5,0.5). A click in the padding is outside the image. Invert pan, zoom and canvas transforms, subtract padding, then divide by content width and height. Reverse those operations to draw. Keep camera geometry independent of detector letterboxing.

Require three distinct non-collinear points, a simple polygon, bounded vertex count and valid normalized coordinates. Reject self-intersections. Test the box bottom centre against the polygon using pointPolygonTest or equivalent. Truncated or hidden feet make membership uncertain. Treat an exact edge as uncertain for a new entry. Trigger immediately on the first reliable strictly inside observation. Use a small calibrated exterior margin and clear duration to prevent flicker on exit. A camera movement or changed crop invalidates calibration until reviewed.

**Proposed overlap rule.** All enabled restricted polygons evaluate independently, one event per breached zone. Outside matching PPE policies use camera defaults. A zone may inherit or explicitly replace defaults, including an empty list for an office. In overlaps combine applicable requirements by union. Evaluate each PPE type once. Attribute it to the highest-priority requiring zone, breaking ties by stable zone ID. Record all contributing zones. Recompute on rule change with a version boundary and no retroactive edits. Never exempt a restricted entry because PPE is present.

### Incident lifecycle

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> PENDING: Reliable PPE absence
    PENDING --> NORMAL: Clear or evidence interrupted
    PENDING --> ACTIVE: Continuous duration reached
    NORMAL --> ACTIVE: Reliable restricted entry
    ACTIVE --> ACTIVE: Same episode updates last seen
    ACTIVE --> REVIEW_REQUIRED: Visibility lost or stream interrupted
    ACTIVE --> RESOLVED: Reliable clear interval
    REVIEW_REQUIRED --> ACTIVE: Same track and evidence returns
    REVIEW_REQUIRED --> RESOLVED: Verified clearance or authorised closure
    RESOLVED --> NORMAL: Ready for a new episode
```

- Key by camera, session, track, category and zone where applicable. Give each occurrence a separate ID. Use monotonic elapsed time for live confirmation, media timestamps for recorded playback and UTC for history. Never accumulate duration across an excessive observation gap.
- Proposed initial PPE threshold is 1.5 seconds of continuous reliable missing evidence. A gap or UNKNOWN interrupts pending confirmation. A brief active occlusion cannot clear a case. After the configured visibility grace period transfer it to review. A camera failure, session end or lost track triggers review immediately when continuity is impossible.
- A continuous breach updates the same record. Acknowledging silences reminders. Cooldown limits reminders for that occurrence. A verified exit followed by genuine re-entry creates a new ID and notification even during an earlier cooldown. Human feedback is independent of lifecycle state.
- Starting priority proposal uses Medium for missing PPE and High for entry. Raise to at least the zone priority. A configurable persistence interval or simultaneous violations may add one level, capped at Critical. Record factors, changes and version. Allow site configuration from Low to Critical.
- Example for reasoning only. A negative helmet observation begins at time 0. A hidden head at 1.0 s resets pending. Clear negative observations from 2.0 to 3.5 s confirm once at 3.5 s. Losing the camera at 4.0 s requires review. It provides no evidence that a helmet was put on.

## Alert sequence and failure boundaries

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Incident service
    participant D as SQLite
    participant F as Evidence store
    participant B as Browser
    W->>S: Confirmed decision and exact frame
    S->>D: Commit incident, pending evidence and event together
    D-->>S: Durable event sequence
    par Notify promptly
        S-->>B: Incident ID, reason, time and pending evidence
    and Finish evidence
        S->>F: Stage and atomically rename protected JPEG
        F-->>S: Success or explicit failure
        S->>D: Commit evidence status and change event
    end
    B->>S: Recover events after last cursor
    S-->>B: Authorised changes and latest state
```

Database failure must surface as a persistence alarm even when the durable event path is unavailable. Keep a bounded retry set with stable IDs, show unpersisted status and stop claiming reliable monitoring if it fills. A disk fault must not create a fake image. See [database recovery](DATABASE.md) and [the delivery contract](API.md).
