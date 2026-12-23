# API and browser contract

**Target interface.** See the running [OpenAPI docs](http://127.0.0.1:8000/docs) for available HTTP routes and [implementation limits](IMPLEMENTATION.md). The pre-event service also has GET `/auth/status`, POST `/auth/setup` and WS `/ws/events?after=<cursor>`. Prefix all paths with `/api/v1`. Writes require `X-SafeSight: 1` plus the authenticated session's `X-CSRF-Token` after login. Authenticated MJPEG and WebSocket handshakes share the session cookie. Do not put credentials in query strings.

## Implemented camera and dashboard changes

- An admin can list `GET /inputs` for source types and keys. `POST /inputs/recording?extension=mp4` accepts the raw video as `application/octet-stream` with a valid Content-Length and returns `key` and `duration` in seconds. Supported extensions are mp4, avi and mov. The maximum body is 256 MiB.
- Camera writes accept `source` (webcam, rtsp, http or file), `input_key` (empty for webcams), `enabled`, name, location, width, height, fps and device. Use the saved `updated` value for changes. Source type and key are fixed. Network keys are local aliases. Credentials and addresses are never accepted through the dashboard. Disabled inputs cannot start.
- Camera status supplies `session`, `capture_fps`, `duplicates`, `uptime`, `media_time` and `duration` when applicable. Recordings report Playback, Ended or Failed. A fresh start replays from the beginning. Incident details and events include `source` and optional `media_time`. Wall time represents the analysis session.
- `GET /analytics/overview` and reports omit playback when no camera is selected. Select a file camera by ID to include that recording only. `GET /system/metrics` requires admin. An unavailable GPU reading is null.
- `GET /events?after=N` replays committed changes for the current session user. The browser resumes its WebSocket after the newest applied sequence and ignores duplicates. Recordings suppress audio.

## Routes and access

**Pre-event updates.** GET `/settings?camera=local` includes zones and policy from one read. Save the revision from when editing started. Optional zone `aspect` records source width divided by height. The editor uses `/cameras/{id}/stream?preview=true` to avoid drawing over server overlays. Policy `cooldown` accepts 0 (off) or 5–3600 seconds. Reminders are changes on the existing incident. GET `/incidents/scopes` includes historical camera and zone choices for operators. The incident list accepts `disposition` as well as `pending`, `since` inclusive and `until` exclusive. Case detail returns `last_observed`, `resolved`, `ack_at`, `context`, `integrity` and `evidence_error`. A missing or failed-integrity snapshot returns HTTP 404. Review decision `Insufficient visibility` requires a note. Explicit closure requires a current revision and REVIEW_REQUIRED state.

All rights below require a matching camera grant where applicable. Admin has supervisor rights. Supervisor has viewer rights. Return only authorised resources. Generate OpenAPI from Pydantic at implementation and document the socket separately.

| Operation | Relative paths | Access and behaviour |
|---|---|---|
| Session | POST `/auth/login`, POST `/auth/logout`, GET `/auth/me` | Rate-limit login. Return the current role, scope and anti-CSRF token on authenticated bootstrap. Logout revokes the session. |
| Camera list and detail | GET `/cameras`, GET `/cameras/{id}` | Viewer. Redacted summaries and health. |
| Camera changes | POST `/cameras`, PATCH or DELETE `/cameras/{id}` | Admin. Validate source, use revision checks and archive referenced cameras. |
| Monitoring | POST `/cameras/{id}/test`, POST `/cameras/{id}/start`, POST `/cameras/{id}/stop` | Supervisor for registered sources. Test with timeout. Start/stop are idempotent. Report transitional state until actually ready or stopped. |
| Live media | GET `/cameras/{id}/stream`, GET `/cameras/{id}/health`, GET `/cameras/{id}/snapshot` | Viewer for stream and health. Supervisor for a fresh still. Multipart JPEG stream and single JPEG respectively. No stored incident created by a GET. |
| Zones | GET or POST `/zones`, GET, PATCH or DELETE `/zones/{id}` | Scoped reads for overlays. Supervisor changes one camera's geometry and rules atomically. |
| Incident reads | GET `/incidents`, GET `/incidents/{id}` | Supervisor case history and timeline. Viewer limited to redacted monitoring alerts. |
| Decisions | POST `/incidents/{id}/reviews`, POST `/incidents/{id}/acknowledge` | Supervisor. Record reviewer from session, preserve history. Optional explicit closure with reason and revision check. |
| Evidence | GET `/incidents/{id}/evidence` | Supervisor or admin with evidence permission. Return authorised manifest or selected media after verifying ownership. Never expose filesystem paths. |
| Analytics | GET `/analytics/overview`, `/analytics/trends`, `/analytics/zones`, `/analytics/heatmap`, `/analytics/cameras` | Viewer for permitted aggregate data. One camera and view revision per heatmap. |
| Reports | GET `/reports/pdf`, GET `/reports/csv` | Supervisor with report permission. Check scope and evidence access separately. Return attachment with generation time. |
| Health and settings | GET `/system/health`, GET `/system/metrics`, GET `/system/model`, GET or PATCH `/settings` | Basic authenticated readiness for viewers. Restrict diagnostics and global settings to admin. Per-user sound preference may stay local. |
| Account management, proposed addition | GET or POST `/users`, PATCH `/users/{id}` | Admin user lifecycle, camera grants and revocation. Protect last administrator. |
| Live changes | WS `/ws/events` | Validate origin, session and subscriptions. Recheck expiry, role and grants. |
| Gap recovery, proposed addition | GET `/events` | Cursor-based authorised durable changes. A full scoped REST refresh is the fallback. |

## Types and validation

- **CameraInput** includes name, location, source discriminant, typed source-specific settings, size, FPS and enabled flag. Use a write-only secret field and a provisioned destination ID. **CameraView** returns opaque ID, safe label, actual versus requested capture details, session ID, status, quality reason, last frame time and revision.
- **ZoneInput** includes camera ID, name, colour, ordered normalized point pairs, restricted/enabled flags, priority, policy mode, required items and view revision. Validate finite coordinates, geometry and item names on the server.
- **IncidentView** carries identifiers, temporary worker label, times, category, lifecycle, severity, observed confidence, reason, applicable versions, last review, acknowledgement, evidence state and revision. **ReviewInput** includes disposition, bounded notes, optional duplicate reference and expected revision. See [data dictionary](DATABASE.md).
- **HealthView** separates capture status, inference readiness, database and evidence availability and event connectivity. Use nullable measurements with units, source and observation time. Unavailable values remain null.
- Reject unknown write fields and unsupported source combinations. Use UUIDs, explicit enums, offset-bearing ISO 8601 timestamps and finite numeric limits. Return 201 for creation, 202 for accepted asynchronous work, 204 for successful deletion or logout.
- Paginate with stable descending timestamp and ID, default 25 and proposed maximum 100. Return items, next opaque cursor and as-of time. Support search, from/to, camera, zone, severity, category, lifecycle and review filters. Apply identical scopes and half-open ranges to exports.
- Errors contain a stable code, safe message, optional field details, request ID and retryability. Distinguish unauthenticated 401, forbidden 403, missing 404, version or ownership conflict 409, invalid input 422, throttling 429 and unavailable service 503. No tracebacks or credential-bearing URLs.

## Event delivery

A durable envelope includes event ID, monotonic cursor, event kind, incident ID, camera, zone when present, revision, occurred UTC, emitted UTC, severity, reason and evidence status where permitted. Use created, updated, acknowledged, reviewed, resolved and evidence-status changes. Health and metric samples are transient and refresh through REST. Keep imagery off the socket.

On connection authenticate and subscribe, buffer bounded incoming changes, then fetch a scoped snapshot with a consistent high-water cursor. Apply newer revisions by ID and drain buffered changes. On reconnect fetch changes after the last applied cursor, advancing only to the server's authorised watermark. Never infer lost events from gaps in a globally filtered sequence. If expired, refresh the full snapshot. Discard retries and stale revisions. Only a newly created episode should sound, once per browser session, with opt-in. Suppress old replayed sounds. Display disconnected state until recovery completes.
