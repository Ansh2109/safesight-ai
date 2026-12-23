# Privacy and security design

Proposed controls. Read the [implementation limits](IMPLEMENTATION.md) before use. The pre-event edition binds locally and supports one first-run administrator. It has no account administration, per-camera access grants, face blur or automatic retention. Anonymous track labels do not anonymize images.

## Phase 8 workstation controls

Only enrol a camera you are authorised to use. [The local wizard](../Add%20network%20source.cmd) stores an alias and exact endpoint under `storage/network.json`. Protect this file with your Windows account. There is no discovery. The backend revalidates private IPv4 literals, port, scheme and path on each connection. No DNS, redirects, credentials in URLs, queries, public IPs, or automatic secondary connections. RTSP uses a single TCP connection for H.264. HTTP requires multipart MJPEG. The decoder receives bytes through a pipe. A local operator who can modify the registry is trusted. Never map an existing alias to a different camera with old zones.

These transports are unencrypted. Only use an isolated, trusted camera LAN. An optional per-process `SS_BASIC_<alias>` value in `username:password` form enables pre-emptive Basic authentication. Use a dedicated read-only account. Avoid shell history, command-line arguments and repository files for secrets. Child decoders receive only a small environment allowlist. Cameras requiring Digest, TLS or tokenised URLs are unsupported. The camera service remains bound to the local computer.

Use trusted recordings. An administrator import checks the container and metadata, limits size, duration and pixel count and disables external MOV references. A separate local FFmpeg process has the workstation user's privileges. This is not an OS sandbox. Stay current on decoder fixes. Retained bytes, including any original audio, remain private under `storage/recordings` even after archive. The dashboard processes video only. Manage storage and backups yourself. No automatic deletion or per-user storage quota is provided.

## Local boundary and permissions

Bind Vite and FastAPI to loopback and allow only expected Host and Origin values. Prefer a same-origin proxy, no broad CORS. Any LAN deployment needs an explicit configuration review, authenticated TLS, network restrictions and a privacy review. A network camera is an outbound connection from the server. It does not require a public dashboard.

| Capability within granted camera scope | Viewer | Supervisor | Admin |
|---|---|---|---|
| Live overlay, minimal alerts, permitted aggregate analytics | Yes | Yes | Yes |
| Test/start/stop a registered source, edit zones | No | Yes | Yes |
| View and review incidents, acknowledge or close | No | Yes | Yes |
| Fetch evidence or export a report | No | With corresponding grant | With corresponding grant |
| Enrol cameras, assign grants, change global settings and models | No | No | Yes |

Deny by default in backend services. Apply scoping before counts, joins, streams, attachments, socket subscriptions and exports. UI visibility is for usability. Audit changes and sensitive reads. Never authorize a file by knowing its ID alone.

## Threats, controls and negative tests

| Risk | Required control | Verification |
|---|---|---|
| Account compromise | Create a first admin locally without default passwords. Use a maintained [Argon2id library](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), random salts and cost calibrated above the current minimum. Limit attempts per account and source. Use generic login failures. | Test throttling, disabled users and hash upgrade. No secrets in responses. |
| Session theft or forged actions | Random opaque server-side sessions, rotated on login and privilege change. Use HttpOnly, SameSite and Secure under HTTPS. Restrict development exceptions to loopback. Use expiry, revocation and [CSRF tokens](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) on writes with origin checks including login. | Test cross-origin requests, missing token, logout, stale cookies, role changes and reconnect. See [session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). |
| Open live channel | Authenticate MJPEG, stills and socket handshakes. Validate exact WebSocket origin, scope, payload size, rate and session lifetime. Terminate live access after revocation. Disable media caching. | Two viewers with different grants cannot exchange streams or incident IDs. Test expiry during viewing against [WebSocket guidance](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html). |
| Camera server acting as a network proxy | Provision explicit host, address, port, scheme and allowed path per camera. Prefer literal approved LAN devices. Validate all resolved IPv4/IPv6 addresses at connect and retry. Pin the checked destination, block redirects and nested media references and enforce decoder protocol and egress restrictions. Refuse access if the decoder cannot enforce them. | Test out-of-scope destinations, DNS changes, unsupported schemes, local services and redirects in isolated fixtures. Follow [OWASP SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html). |
| Camera and broker credentials | Store secret references in SQLite, actual secrets in protected local configuration or OS credential storage. No secrets in UI readback, logs, tracebacks, shell history, version control or command arguments. Restrict decoder diagnostics. | Inspect sanitised logs on authentication failure. Revoke or rotate credentials independently. |
| Uploaded media and paths | Allow approved containers only, enforce configurable byte, duration, pixel and decode-time limits. Check signature and actual stream, isolate decoding and forbid external URLs. Generate storage keys, reject traversal, alternate data streams and escaping links. Store privately. | Reject mismatched, oversized, corrupt and externally referencing files. See [file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). |
| Evidence leak or tampering | Recheck access for each file. Resolve only managed keys under a private root with Windows ACLs. Record hashes, access and deletion. Escape report text and neutralize spreadsheet formula cells. | Verify a viewer cannot obtain media through exports or a second camera. Expired references never expose other files. |
| Model and dependency supply chain | Use pinned sources, reviewed hashes, resource limits, locked environments and no automatic remote code or downloads. | Reject altered files before load and test with network disabled. Follow the [model review procedure](MODEL_CARD.md). |

## Data minimization

Use consenting participants and tightly framed, controlled demonstrations. No face recognition, identity linkage or automatic disciplinary action. Store required event evidence only. Restrict screenshots, clips, derived reports, cached copies and backups. If face blurring is required, apply it before durable storage and verify it. If it fails, withhold the image and flag the case.

An authorised operator should select documented retention periods before collecting real evidence. Separate incident metadata, media, audit and backup retention. Run and audit expiry, report failures and handle approved early deletion. Redact notes before external sharing. Validate local site permissions and legal obligations before any real deployment. Never claim legal or safety certification from prototype tests.
