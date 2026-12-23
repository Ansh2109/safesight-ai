# SafeSight AI

**Independent pre-event build · 23 December 2026 · Windows · Branch `pre-event`**

**Start here** · [See each phase in order](docs/PROGRESS.md) · [Open SafeSight](SafeSight.cmd)

| Windows check | What happens | Webcam |
|---|---|---|
| [Phase 1](Phase%201%20check.cmd) | Checks installation, accounts, database and dashboard | Off |
| [Phase 2](Phase%202%20check.cmd) | Opens two independent browser sessions, stops and reopens the camera | On after you confirm, no AI or recording |
| [Phase 3](Phase%203%20check.cmd) | Runs CPU and RTX checks and measures detections on local validation images | Off |
| [Phase 4](Phase%204%20check.cmd) | Tests individual tracking, ambiguous PPE, public photographs and recorded motion | Off |
| [Phase 5](Phase%205%20check.cmd) | Checks polygons, overlapping rules, a recorded entry and exit, and Chrome editing | Off |
| [Phase 6](Phase%206%20check.cmd) | Checks deduplication, snapshot integrity, storage failure, acknowledgement, review and restart | Off |
| [Phase 7](Phase%207%20check.cmd) | Checks dashboard actions, alert sounds, multiple tabs and lost-message recovery | Off |
| [Phase 8](Phase%208%20check.cmd) | Exercises local RTSP and MJPEG streams and recorded video with the real models | Off |

Close other camera applications before Phase 2. Run one check at a time. The physical PPE exercise is a separate activity.

SafeSight runs on this laptop. It shows webcam video, checks hardhats and high-visibility vests, and watches a floor area you draw. Confirmed events produce alerts and time-stamped pictures for human review. It can miss violations or raise incorrect alerts. Never use it as a substitute for a safety officer or an interlock.

## Start on this laptop

1. Open [SafeSight.cmd](SafeSight.cmd) in `A:\hackanthin\safesight-ai`. Leave its console open. The local page is [127.0.0.1:8000](http://127.0.0.1:8000/). Start the app once. No camera opens on sign-in.
2. Choose your first administrator username and a password of at least ten characters. Store the password securely. This local edition has no password recovery service. There is no default password.
3. Choose **Preview only** to check lighting and camera position without AI or automatic incident pictures. Click **Stop preview** when ready. Choose **Start monitoring** to load the models. **Live** means the camera supplies frames. **Running** means analysis is active. **Alerts online** means this browser can receive event notifications. The speaker enables sound for this tab.
4. Check **Safety zones**. With the webcam running choose **New zone**, click at least three floor points, name the area and save. Use the numbered coordinate fields or drag corners. Keep the camera fixed. A changed viewpoint requires redrawing the zones. Start with a harmless test boundary.
5. Open **Incident center** to inspect evidence, acknowledge an alert or record a decision. **Analytics** shows the ledger and lets you export PDF and CSV. Exports and manual downloads are private files. The browser controls where they go.
6. Click **Stop monitoring** before closing the app. Closing a tab or signing out leaves the backend monitoring. Press **Ctrl+C** in its console to stop the server.

## Connect another camera or review footage

In **Cameras → Add camera**, choose a source, name and location. Choose a size and frame limit, then save. **Test** looks for a real frame and releases an idle input afterwards. **Open monitor** selects it. Stop a source before editing, disabling or archiving it. A different view needs fresh zone calibration.

| Source | What to do |
|---|---|
| Local webcam / USB | Select the Windows device index. The laptop camera is usually 0. Each active entry needs its own device. |
| RTSP or mobile MJPEG | On this computer run [Add network source.cmd](Add%20network%20source.cmd). Enter an alias and the exact private IPv4 stream address from your authorised camera. Choose the matching source type, refresh the alias list and select it. RTSP uses H.264 over TCP. HTTP needs multipart MJPEG. Read [supported access and limits](docs/SECURITY.md) before connecting. |
| Recording | Import an authorised MP4, AVI or MOV up to 256 MiB and 30 minutes, or select an existing import. Use **Preview only** to check it, then **Analyze recording** to play from the start with AI. Playback finishes automatically. |

Recordings and network sources require FFmpeg and FFprobe on PATH. Both are available on this laptop. The setup script does not install them. Keep originals and incident evidence private. Imported copies stay under `storage/recordings` after archive. Playback events show the position in the file, appear in Incident center and stay silent. **Analytics → All live cameras** excludes playback. Select the recording for its own totals and exports.

**Reading FPS** · Capture counts frames accepted after the configured limit and removal of identical live buffers. Analysis counts processed frames. Display estimates visible picture changes in this browser over two seconds. Low light, camera exposure and static scenes can reduce those figures. Check **Camera health → Repeats discarded** before increasing the frame limit.

## Reviewing an incident

Open **Incident center** and select a case. Compare its picture with the reported worker number, frame, time and zone. **Verified** under snapshot integrity means the saved bytes still match the recorded checksum. This says nothing about whether the AI was right. Acknowledge receipt, then use **Decision** to record your judgement. If the image is unclear, choose **Insufficient visibility** and explain why. After a lost track, **Close** records a human decision. Only a reliable clear interval counts as automatic resolution.

Under **Safety zones → Camera rules**, reminders are off by default. Choose 5–3600 seconds to repeat a still-visible breach until acknowledged. A genuine new entry always alerts immediately.

## Guided physical check

Run [Guided check.cmd](Guided%20check.cmd) with the main camera stopped. It opens a dedicated Chrome session on port 8019. The camera waits for **Begin camera check**. Only use consenting participants in a well-lit, safe indoor space. Have the hardhat and vest ready. The stages cover neither item, a held helmet, each item worn alone, both together, entry and exit. Select the optional second participant exercise before starting if two people are ready. Keep your whole body visible, including feet. The orange area is on the right of the image. Use **Stop monitoring** or close that Chrome window to end early.

The guided check uses `.cache\guided-<time>` with a private test database, local incident JPEGs and after each completed stage a count file called `observations.json`. The counts reflect model output during each prompt. They do not establish what the participant actually wore. Compare the results manually. Ordinary operator records live in `storage`. These folders are excluded from Git and are readable by anyone with sufficient Windows file access. No automatic deletion or encryption is configured.

## Adjusting detection sensitivity

New camera policies use **Balanced**. Previously saved settings are preserved. Select the new profile under **Safety zones → Camera rules** to use both hardhat outputs. The [measurements](docs/MODEL_CARD.md) include false detections and misses. The live dashboard now shows selected-source activity, known and uncertain PPE counts and an hourly chart. Enable sound to hear a short test and adjust the volume for the current browser tab.

In **Safety zones → Camera rules → Detection sensitivity**, you can also use one threshold for all PPE items. **More sensitive · per item** is optional. It accepts some lower confidence boxes. On the development images it found more missing items and made more incorrect predictions. Select **Apply rules** to save the setting for that camera. An uncertain result means a person needs to check the view. See [class-by-class results](docs/MODEL_CARD.md).

## How it works

- OpenCV opens each webcam once. The service keeps the latest frame so slow processing cannot build up a long queue. MJPEG sends a series of JPEG images to React. Deep learning runs locally through ONNX Runtime on the RTX 4060, or on CPU if selected.
- YOLOv8n Pose locates people and checks visibility. ByteTrack assigns short-lived numbers. Balanced uses ND and SafetyVision for hardhats, ND for missing hardhats and SafetyVision for vest checks. These models can be wrong. See [measured results and sources](docs/MODEL_CARD.md).
- An item must match a worker's head or torso. A missing detection alone means **UNKNOWN**. Default PPE alerts require 1.5 seconds of continuous explicit negative evidence. Entry uses the lower centre of the person box with visible ankle evidence. Edge contact is uncertain. A clear condition must persist for one second. Loss of visibility sends an unresolved event to review.
- The server saves an annotated image from the confirming frame. SQLite keeps incident history, including evidence failures. A WebSocket delivers events to signed-in tabs. Tabs reconnect using the last received event number. Internal times use UTC. The dashboard uses India time.

## Commands from the project folder

The workstation already has the dependencies and model files. The PowerShell session setup puts temporary files, dependencies and caches on A:. Node 24, npm, uv and Chrome are prerequisites. Run these separately as needed.

```powershell
.\scripts\start.ps1 -Check
.\scripts\start.ps1
# To choose CPU execution with the installed environment
.\scripts\start.ps1 -Cpu
# To reinstall on a clean Windows x64 checkout, after reviewing model rights
.\scripts\setup.ps1 -Models
```

Setup uses a managed Python 3.12.16 in `backend\.venv`, a locked uv profile and `npm ci`. Use `-Cpu` for the CPU-only installation. Pass `-Models` only for the explicit, pinned downloads. The runtime never fetches weights. A failed checksum blocks loading. The GPU installation and npm build were performed in steps. A completely clean-machine install remains to be tested.

## What has been verified

Read [progress](docs/PROGRESS.md), [tests](docs/TESTING.md), [technical scope](docs/IMPLEMENTATION.md) and [credits](docs/EXTERNAL_RESOURCES.md). Live video and CUDA processing were tested. Public validation images exercised both PPE categories and a two-tab restricted-zone alert. The guided live scenarios remain open. Missing-helmet and missing-vest detection rates are limited. The prototype has no certification.

## Reference documents

[Requirements](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Database](docs/DATABASE.md) · [Security](docs/SECURITY.md) · [Original environment](docs/ENVIRONMENT.md) · [Roadmap](docs/PLAN.md) · [Demo](docs/DEMO_GUIDE.md) · [Competition boundary](docs/COMPETITION.md) · [Developer instructions](AGENTS.md)

The Phase 0 documents describe the larger intended product. This independently authorised build predates the competition. Keep its files and Git history separate from any competition entry. The user handles Round 1.
