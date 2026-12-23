# External resources and declaration register

## Used by the independent pre-event build · 22–23 December 2026

- OpenAI Codex assisted with code, local commands, integration, model selection, testing, documentation and UI inspection. No generated detections or simulated telemetry enter the operator database. Round 1 remains separate.
- Phase 8 uses the local FFmpeg and FFprobe 9.1 executables. No executable or media is redistributed. See [protocol restrictions](https://ffmpeg.org/ffmpeg-protocols.html) and [demuxer options](https://ffmpeg.org/ffmpeg-formats.html). The single-connection reader follows [RTSP 1.0](https://www.rfc-editor.org/rfc/rfc2326) and the H.264 packet forms in [RFC 6184](https://datatracker.ietf.org/doc/html/rfc6184). Test-only transcodes use the public street clip credited below. The CPU and GPU load indicators use psutil and the installed NVIDIA driver utility.
- [Backend dependencies](../backend/pyproject.toml) and [resolved packages](../backend/uv.lock) cover FastAPI, Uvicorn, SQLAlchemy, Alembic, Argon2, OpenCV, NumPy, PyTorch, ONNX Runtime, Ultralytics ByteTrack, psutil and ReportLab. [Frontend packages](../frontend/package.json) and [lockfile](../frontend/package-lock.json) include React, Vite, TypeScript, Tailwind, Lucide, Inter Variable, TanStack Query, React Router, React Hook Form, Zod, Konva, Recharts, Playwright and Vitest. The local Button uses the [shadcn/ui](https://ui.shadcn.com/docs/components/button) variant approach. Check original licence files before redistribution.
- [Pinned model list, credits and test results](MODEL_CARD.md). All three ONNX files contain AGPL-3.0 metadata. The [ND PPE card](https://huggingface.co/nduka1999/nd_ppe_yolo11s) additionally displays an MIT tag. The conflict, training data rights and redistribution terms need review. No model binaries or dataset files are committed. No competition eligibility is implied.
- Ultralytics, [Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/), November 2026 archive retrieved from the [release](https://github.com/ultralytics/assets/releases/download/v0.0.0/construction-ppe.zip) for development evaluation. SHA-256 `e5817aa9c73f33e525d76ca6bc6af4e4eac9dcea9bcfef1cfd1a71c09fbc1232`. The 200 validation images include human-collected and generated examples. See the archive's README and LICENSE for attribution and terms. Test images and annotated derivatives stay in private test directories.

**Inventory as of 22 December 2026.** Distinguish research inputs from dependencies actually shipped. No competition code, model binary, copied application implementation, dataset images, paid API, hosted inference service or camera footage was used to build a prototype in Phase 0.

## Used for planning

- The team brief and [AH-04 listing](https://www.scetathon.com/problems), [event schedule](https://www.scetathon.com/), [rules](https://www.scetathon.com/guidelines) and [Round 1 template](https://www.scetathon.com/SCETATHON%202.0%20Idea%20submission%20Template.pptx) informed the requirements. SCET is the organiser. Use its template for the intended submission.
- OpenAI Codex assisted with workstation inspection, web and registry research, reasoning, drafting these planning documents and document checks. AI assistance must be declared in the idea submission and final demonstration. Maintain a dated log of further tools, tasks, generated work, human review and modifications.
- 22 December 2026, Round 1. OpenAI Codex and ChatGPT Spaces helped populate the organiser's template, draft the narration and check slide layouts. ReportLab generated the rehearsal PDF, with pypdf and Poppler for review. The team still needs to check its details, record the video and verify the final submission. Slide 7 includes the AI disclosure and research links.
- Existing local tools for inspection and document validation included PowerShell, Python, uv, npm, Git, NVIDIA SMI, FFmpeg version reporting, markdown-it-py 4.2.0 (MIT) and Beautiful Soup 4.14.3 (MIT). None of the document validation tools are required runtime dependencies.
- Read-only public metadata sources included [PyPI](https://pypi.org/), [npm](https://registry.npmjs.org/), [PyTorch wheel indexes](https://download.pytorch.org/whl/cu130/) and [Hugging Face model metadata](https://huggingface.co/api/models/ayushgupta7777/safetyvision-yolov8?blobs=true). No camera data was sent. The default Python torch CPU runtime was queried only for build and device status.
- Technical references include [Ultralytics tracking](https://docs.ultralytics.com/modes/track/), [NVIDIA driver compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html), [ONNX Runtime CUDA](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html), [SQLite](https://sqlite.org/wal.html), [Node LTS](https://nodejs.org/en/about/previous-releases), [Vite](https://vite.dev/guide/), [Tailwind](https://tailwindcss.com/docs/installation/using-vite), [shadcn/ui](https://ui.shadcn.com/docs/installation/vite), [uv](https://docs.astral.sh/uv/) and the [OWASP references](SECURITY.md). Diagrams are original planning descriptions in Mermaid notation.

## Models and datasets considered

| Work and credit | Terms and action before use |
|---|---|
| Ayush Gupta, 2026, [SafetyVision YOLOv8](https://huggingface.co/ayushgupta7777/safetyvision-yolov8) v2 small and v1 nano | Publisher lists AGPL-3.0 for weights. Cite author, model name, version, URL, licence and modifications. Review trust, data rights and publication obligations before choosing. Only [published metadata](MODEL_CARD.md) was read. |
| v2 training sources per publisher, Roboflow Universe | `ppe-combined-9bprl-mmcaf` v1, `hardhat-safetyvest` v1, `fall-detection-ca3o8` v4, `safety_ppe` v1 and `construction-safety-gears-vcbdq` v1. v1 uses [PPE-Combined v1](https://universe.roboflow.com/mazz-maxx/ppe-combined-9bprl-mmcaf). Individual authors, rights and downstream terms remain unverified. Do not assume a uniform licence. |
| [innovativeskipper / ppe-compliance-yolov8](https://huggingface.co/innovativeskipper/ppe-compliance-yolov8) | Card labelled MIT. Underlying weights and permission chain unresolved. Research alternative only. |
| [Roboflow Universe Projects, Construction Site Safety](https://universe.roboflow.com/roboflow-universe-projects/construction-site-safety) | Project displays CC BY 4.0. Confirm exact v27 match and contents before use. Record creator, version, link, modifications and source image terms. |
| [Ultralytics Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/) | November 2026 core listed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute Ultralytics, source, licence and changes. Verify each additional image credit and archive version. Dataset licence differs from training software terms. |
| [Ultralytics YOLO](https://www.ultralytics.com/license) and ByteTrack | Community Ultralytics package declares AGPL-3.0. Credit the [ByteTrack research](https://arxiv.org/abs/2110.06864) by Zhang et al. Track the actual implementation's licence. The planned integration uses Ultralytics' implementation. |
| Future local evaluation footage | Obtain permission, record intended use, access, retention and annotation provenance. Do not publish identifiable media with the repository. None collected. |

The team has not selected a project licence or granted publication rights. Resolve compatibility with the [Ultralytics licensing guidance](https://www.ultralytics.com/license) before adoption, including obligations for source availability and distribution. Do not silently assume event eligibility waives a licence. If incompatible, select a separately cleared detector and tracker or declare the limitation. No paid licence assumed.

## Candidate software inventory

See [version plan](ENVIRONMENT.md) for exact candidate releases. This is a planning inventory of principal licences. Check the actual selected archives, generated source and transitive notices at kickoff, including after upgrades.

| Group | Packages and principal notices to retain |
|---|---|
| Runtime and tools | CPython PSF licensing, Node.js MIT and bundled notices, npm Artistic-2.0, uv MIT or Apache-2.0, Git GPL-2.0, SQLite public domain. NVIDIA and Microsoft components have their own terms. Record use separately from redistribution. |
| ML | torch and torchvision BSD-family plus bundled component terms, ONNX Apache-2.0, ONNX Runtime MIT, NumPy and SciPy BSD-family plus bundled notices, lap BSD-2-Clause, psutil BSD, Ultralytics as above. Check CUDA, cuDNN and monitoring library terms. |
| Media | [opencv-python](https://pypi.org/project/opencv-python/) Apache-2.0 OpenCV core, MIT packaging and included third-party notices. [FFmpeg](https://ffmpeg.org/legal.html) terms depend on build. The separately installed executable reports GPL enabled. Do not bundle it by default. |
| Server | FastAPI, Pydantic, pydantic-settings, SQLAlchemy, Alembic and argon2-cffi MIT. Uvicorn, websockets, HTTPX and ReportLab BSD-family. python-multipart Apache-2.0, tzdata Apache-2.0 with underlying time-zone data notices. Optional paho-mqtt EPL-2.0 or BSD-3-Clause. |
| Web | React, React DOM, react-is, React type definitions, Vite and React plugin, Tailwind and Vite plugin, shadcn/ui, React Router, TanStack Query, React Hook Form and resolvers, Zod, Recharts, Konva, react-konva and optional Zustand MIT. TypeScript Apache-2.0. Lucide React ISC with applicable upstream icon notices. |
| Quality | pytest, Ruff, Vitest, Testing Library, jsdom, ESLint, typescript-eslint and Prettier MIT. Playwright Apache-2.0, browser binaries separately licensed. |

## Declaration workflow

At first use, record date, resource name, exact version or commit, source URL, author, licence and notice location, purpose, modifications, evidence of permission, distribution status and reviewer. Add the resolved dependency and model manifests, downloaded-file digests and actual external API data flows. Preserve required notices. Track AI tools and generated changes even when edited. Reconcile this register against the final repository, presentation and demo. Give separate credits for planning and implementation.

Suggested planning disclosure, to adapt to actual team use

> We used OpenAI Codex for environment inspection, public-source research and the initial product and architecture plans. We reviewed published PPE model and dataset metadata. No competition application or prototype was built during this planning work.

## 23 December 2026 · Offline tracking test

[People waiting to cross the street](https://commons.wikimedia.org/wiki/File:People_waiting_to_cross_the_street.webm) by Amada44, 20 December 2015, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Unmodified [source video](https://upload.wikimedia.org/wikipedia/commons/d/d2/People_waiting_to_cross_the_street.webm) in the ignored A: cache. The test samples it, overlays tracks and a test polygon, then discards its temporary evidence. No footage is distributed. No worker identity labels or PPE ground truth. Codex assisted with implementation and testing.
