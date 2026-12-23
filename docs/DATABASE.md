# Database plan

For the pre-event schema, consult [001](../backend/migrations/versions/001_base.py), [002](../backend/migrations/versions/002_safety.py) and [003](../backend/migrations/versions/003_episode_history.py). The design below includes future entities. SQLite stores UTC epoch seconds in `storage/safesight.sqlite`.

**[Migration 004](../backend/migrations/versions/004_inputs.py)** adds `source` and `input_key` on cameras, `source` on samples and incidents, and nullable `media_time` in seconds on incidents. Historical rows default to webcam. Unique indexes apply to unarchived webcam device indices and unarchived pairs of source type and input key. The key is a local alias or a SHA-256 filename. No addresses or passwords are needed in these tables. Playback timestamps and UTC confirmation times serve different purposes. Reports use the saved source to separate playback from live activity.

**Migration 003.** New confirmations preserve the applied policy, contributing zone definitions, observed duration and entry contact where available. Each has a last observed violation time, separate clearance time, acknowledgement time and event reasons. Older cases retain their IDs. Missing measurements and checksums stay unknown. Existing resolutions and acknowledgement events supply historical dates where available. The partial unique index covers new active and review cases by camera, session, track, category and scope. Each restricted zone gets its own scope. The same PPE item counts once across overlapping zones. Files remain outside the web root. The list checks file presence and size. Detail and download verify recorded SHA-256. Existing files without a digest are marked unchecked. Back up stopped storage before upgrading a populated installation.

Use SQLAlchemy repositories and Alembic migrations. Start with a local SQLite file outside served content. Store media on disk and controlled references in SQL. A row represents an incident, never a video frame.

## Relationships

```mermaid
erDiagram
    USERS ||--o{ AUTH_SESSIONS : signs_in
    USERS ||--o{ CAMERA_GRANTS : receives
    CAMERAS ||--o{ CAMERA_GRANTS : permits
    CAMERAS ||--o{ ZONES : contains
    ZONES ||--o{ ZONE_RULES : versions
    CAMERAS ||--o{ MONITORING_SESSIONS : runs
    MODEL_REGISTRY o|--o{ MONITORING_SESSIONS : powers
    MONITORING_SESSIONS ||--o{ INCIDENTS : observes
    ZONES o|--o{ INCIDENTS : primary_zone
    INCIDENTS ||--o{ INCIDENT_EVIDENCE : documents
    INCIDENTS ||--o{ INCIDENT_REVIEWS : receives
    USERS ||--o{ INCIDENT_REVIEWS : records
    INCIDENTS ||--o{ INCIDENT_EVENTS : changes
    CAMERAS ||--o{ CAMERA_HEALTH_LOGS : reports
    MONITORING_SESSIONS ||--o{ OBSERVATION_BUCKETS : aggregates
    USERS o|--o{ AUDIT_LOGS : initiates
    USERS o|--o{ SYSTEM_SETTINGS : revises
```

## Data dictionary

Use opaque UUID primary keys, foreign keys, UTC creation times and UTC update times for mutable records. Append-only history carries an event time and actor instead of mutable updates. Client-facing dates include an explicit offset. Validate types and ranges in schemas and constraints. A question mark below means optional.

| Table | Required information and main constraints |
|---|---|
| users | Unique normalized login, display name, password hash, ADMIN/SUPERVISOR/VIEWER, enabled flag, credential revision. Disable accounts to preserve attribution. |
| auth_sessions | User, opaque token digest, CSRF binding, issued, idle and absolute expiry, revoked time. Unique digest and expiry index. Distinct from camera sessions. |
| camera_grants | User and camera, unique pair. Store evidence and report access flags. Roles limit permissions even if a grant is broader. |
| cameras | Name, location, source type, source identity, redacted endpoint reference, private credential reference, requested width/height and FPS, enabled and desired monitoring flags, default policy version, view revision, archive time. Unique active physical source. |
| zones | Camera, name, colour, normalized vertices, view revision, priority, restricted and enabled flags, archived time and edit revision. Unique active name per camera. |
| zone_rules | Zone, version, effective time, inherit/replace mode, required item set, timing/confidence overrides and author. One immutable record per zone version. An explicitly empty set differs from inheritance. |
| model_registry | Name, version, source, licence, digest, artifact key, runtime, input specification, labels and mapping, validation state and reference to evaluation. Unique digest and mapping revision pair. |
| monitoring_sessions | Camera, started, ended, termination reason, model revision if available, actual device, resolution, media mode, rule/config snapshot. At most one live owner per camera. Permit preview without a model. |
| incidents | Camera, session, track, primary zone?, contributing zones, episode ID, category, state, severity and risk factors, detection confidence score, explanation, first seen, confirmed, last observed, resolved?, acknowledgement actor/time?, latest review status, frozen rule and model versions, normalized contact point?, view revision and row version. |
| incident_evidence | Incident, kind, unique storage key, sequence and capture time, media offset?, status, MIME, byte count, digest, privacy treatment, expiry, failure reason?, deletion time?. One confirming snapshot identity per incident. |
| incident_reviews | Incident, reviewer, disposition, notes, created time, duplicate target? and optional superseded review. Append corrections. Preserve prior opinions. |
| incident_events | Increasing durable cursor, stable event ID, incident, camera, type, occurred time, record revision, safe change summary and delivery state. Unique incident/revision pair. Supplies transition history and reconnect recovery. |
| camera_health_logs | Camera, session?, observed time, health, reason, quality values, last good time, downtime and recovery. Store changes and limited summaries. |
| observation_buckets | Session, camera, primary zone scope, item, rule version and UTC minute. Counts of eligible compliant, violating and unknown worker-item seconds. Unique bucket dimensions. Keep downtime separately. |
| audit_logs | Actor or system, time, action, target ID and type, success/failure, request correlation ID and sanitised changes. No frames, tokens or credentials. |
| system_settings | Scope, key, revision, typed value, effective time and actor. Unique scope/key/version. Preserve prior settings including camera defaults. No plaintext secrets. |

## Integrity and query plan

- Enable foreign keys on **each** connection and test enforcement. Use composite references or validated transactions to ensure incident session and zone belong to the same camera. Archive cameras and zones instead of cascading away incident history. Keep the name, geometry and policy snapshot used at decision time.
- Keep NORMAL and PENDING in session memory. At confirmation create one durable episode. Enforce uniqueness for open episodes on camera, session, track, category and a non-null zone scope key. Use a reserved camera-wide scope for absent zones because unique indexes otherwise allow multiple nulls. A partial unique index limited to ACTIVE and REVIEW_REQUIRED allows recurrence after genuine resolution. Check state, score in [0,1], contact bounds, valid timestamps and nonnegative counters.
- Index incidents by (camera, confirmed time, ID), (zone, confirmed time), (state, severity, confirmed time) and (review status, confirmed time). Index reviews by (incident, created time), evidence by (incident, kind) and (status, expiry), health by (camera, observed time), events by (camera, cursor) and audit by (target, time). Inspect query plans before adding more.
- Use optimistic revision checks on edits and transitions. Concurrent review attempts must not silently overwrite each other. Use stable episode IDs and idempotency keys on retries. Advance state and append a change event in one transaction. Acknowledge only after commit. Coalesce repetitive last-seen updates.

## Crash and storage recovery

1. One writer handles short transactions. Keep bounded waits, backoff for transient locks and an explicit full/error condition. Use [SQLite foreign keys](https://www.sqlite.org/foreignkeys.html) and check [WAL compatibility](https://www.sqlite.org/wal.html) as described in [the environment plan](ENVIRONMENT.md). Keep local disk and one active writer even with WAL.
2. Commit an incident, PENDING evidence row and event together. Hold the confirming frame until encoded, inside the evidence memory budget. Use a private temporary file on the same volume, check the write, rename atomically and mark READY with size and digest. A failed write becomes FAILED with a safe reason and an alert. Never substitute a later frame.
3. On startup reconcile pending rows with verified files. Quarantine unmatched files, mark missing captures incomplete, retire interrupted sessions and move their active incidents to review. Database and file operations cannot form a single atomic transaction.
4. Mark expired media for deletion, remove only the validated managed key, record the outcome and retry failures. Retain or erase metadata under the separately configured policy. Alert before available space runs out. Pause optional clips first.
5. For each migration back up the database consistently with its journal state and media manifest. Test a clean upgrade, an upgrade from prior data, foreign key checks, recovery and a restore to an isolated location. Review generated Alembic changes and SQLite batch table rewrites. Avoid destructive auto-migration on startup.

For PostgreSQL portability use SQLAlchemy UUID, JSON with schema validation, explicit checked states and UTC-aware application values. Normalize SQLite values on read. Avoid SQLite-specific date grouping for local days. Convert half-open local calendar ranges to UTC before querying. Validate equivalent indexes, transaction retries and migrations on PostgreSQL before claiming support.
