# Development environment and version plan

**Pre-event update, 23 December 2026.** A managed Python 3.12.16, isolated backend environment, uv and npm locks, models, caches and private storage now reside on A:. See [results](PROGRESS.md) and [setup](../README.md). The inspection below is a historical baseline from 22 December before installation.

## 1 · What is on the laptop

| Area | Observed | Consequence |
|---|---|---|
| Workspace | `A:\hackanthin` was empty including hidden entries, outside a Git repository | Only planning documents were added. Start Git in `safesight-ai` at official kickoff. |
| OS and shell | Windows 11 Home Single Language x64, build 26300. PowerShell 7.7.0, RemoteSigned, India Standard Time | Use PowerShell and `npm.cmd`. No machine-wide policy changes. |
| CPU and RAM | Core i7-13620H, 10 cores / 16 threads, one 16 GiB module. About 1.93 GiB free when sampled | Close unused applications before benchmarking. Use batch one, one camera and no replay initially. |
| Storage | A: fixed NTFS, 74.33 GiB free. C: 4.20 GiB free. E: 8.66 GiB free | A: is the working volume. C: also hosts the default temporary directory. Avoid staging large wheels there. |
| Camera | USB2.0 HD UVC WebCam, Windows status OK. USB Video Device driver 10.0.26100.9974 | Detected only. Device index, privacy permission, exclusive access, image quality, 720p and actual FPS await Phase 2. No frames were captured. |
| Graphics | Intel UHD driver 32.0.101.6790. NVIDIA GeForce RTX 4060 Laptop GPU, WDDM, Windows driver 32.0.15.9200, NVIDIA 592.00 | NVIDIA reports compute capability 8.9, 8,188 MiB total and 7,310 MiB free at sampling. Use the dedicated GPU reading over the smaller CIM AdapterRAM value. |
| Python | Default `C:\Python314\python.exe` 3.14.6, pip 26.2. uv 0.13.6 also sees 3.14.9, 3.13.0 and 3.8.10 | No 3.12 found. The launcher lists fewer interpreters than uv. uv also flagged a stale Anaconda registry entry. Leave existing environments alone. |
| JS and Git | Node v24.19.0, Krypton LTS, npm 11.17.0, Git 2.51.0.windows.1 | Keep these. Node meets the proposed tooling's engine ranges. |
| Native tools | FFmpeg and ffprobe 9.1 full GPL-enabled build. Microsoft x64 VC runtime v14.51.36247.00. No `nvcc` on PATH | Check actual OpenCV codecs separately. No CUDA compiler planned for prebuilt wheels. |
| Default Python libraries | torch 2.11.0+cpu, SQLite 3.50.4, NumPy 2.4.4, SciPy 1.17.1, both OpenCV standard and contrib 4.13.0.92 | This interpreter cannot run CUDA PyTorch. The two OpenCV packages share `cv2`. Install [one variant](https://pypi.org/project/opencv-python/) in the isolated project. |
| Other default Python packages | FastAPI 0.136.1, Uvicorn 0.41.0, Pydantic 2.13.4, pydantic-settings 2.15.0, SQLAlchemy 2.0.52, HTTPX 0.28.1, pytest 9.0.3, ReportLab 5.1.0, websockets 16.0, argon2-cffi 25.1.0 | Inventory only. Do not copy global packages into the project. |

## 2 · Missing pieces and installation order

- The default package inventory lacked Ultralytics, torchvision, lap, ONNX, ONNX Runtime, Alembic, Ruff and optional Paho MQTT. Neither frontend nor backend dependencies are installed for this project. No verified model, calibration clips or labelled local test set exist here.
- At kickoff, use process-local paths on A: for `UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR`, `TEMP`, `TMP`, `npm_config_cache` and `PLAYWRIGHT_BROWSERS_PATH`. Keep caches outside the source tree. Reserve space for the virtual environment, package extraction, camera evidence and Windows operations. Recheck both volumes before downloading. Never delete unrelated files to make space.
- Prefer [CPython 3.12.16](https://www.python.org/downloads/release/python-31216/) x64, listed as downloadable by uv. This line is security-only. Use [uv-managed builds](https://docs.astral.sh/uv/guides/install-python/) and record the interpreter provenance and actual patch. Use a later supported 3.12 patch if needed after rechecking wheels and SQLite. Create `backend\.venv` without global site packages.
- Resolve dependencies in separate CPU and NVIDIA profiles. Keep torch and torchvision on the explicit [official index](https://pytorch.org/get-started/previous-versions/). Lock one ONNX runtime distribution per profile. Do not install Ultralytics export extras indiscriminately. Disable automatic package, model and telemetry network activity and prove offline use.
- Generate `backend/pyproject.toml`, `uv.lock` in the backend and `frontend/package-lock.json` during Phase 1. Use mutually exclusive extras or separate verified locks for the device profiles. Include transitive hashes and package sources. Recreate in a clean environment, check dependency consistency and run smoke tests. Record actual versions in [the register](EXTERNAL_RESOURCES.md).

## 3 · Recommended version candidates

Read from [PyPI](https://pypi.org/), [npm](https://www.npmjs.com/), wheel listings and upstream documentation on the assessment date. Exact numbers are a starting point for resolution. Recheck release advisories and all peer constraints at kickoff. No installation, dependency solve or integration test has been performed.

| Purpose | Candidate releases | Why |
|---|---|---|
| Model and tracking | ultralytics 8.4.253, torch 2.14.1, torchvision 0.29.1, lap 0.5.14, scipy 1.18.1 | Matched official PyTorch pair, ByteTrack assignment support. Use the base package with explicitly chosen runtime. |
| Exported YOLO | onnx 1.24.0 for offline inspection, onnxruntime-gpu 1.30.0 or onnxruntime 1.30.0 | Selected ONNX artifact avoids loading a third-party Python checkpoint. Match CUDA family below. |
| Frames and telemetry | opencv-python 4.13.0.92, numpy 2.5.5, psutil 7.2.2 | Familiar OpenCV 4 capture APIs. NumPy meets published OpenCV and SciPy bounds. |
| Service | fastapi 0.168.4, pydantic 2.14.4, pydantic-settings 2.16.4, uvicorn 0.58.0, websockets 17.4 | Typed API, runtime validation, single ASGI server, native browser WebSocket. |
| Storage and identity | SQLAlchemy 2.1.10, Alembic 1.20.1, tzdata 2026.6, argon2-cffi 25.1.0 | Migrations, Windows time-zone data and password hashing. Check linked SQLite before selecting WAL. |
| Later features | reportlab 5.2.0, python-multipart 0.0.37 for uploads, paho-mqtt 2.2.0 if enabled | Standard library CSV and logging suffice. |
| Python quality | pytest 9.2.0, httpx 0.29.0, ruff 0.17.8 | Test routes and lifespan behaviour with the pinned Starlette dependency. |
| Web foundation | react, react-dom and react-is 19.3.1, @types/react 19.3.4, @types/react-dom 19.3.0, vite 8.4.5, @vitejs/plugin-react 6.4.0, typescript 6.0.3 | Keep React peers aligned. [typescript-eslint](https://www.npmjs.com/package/typescript-eslint/v/8.77.0) 8.77.0 requires TypeScript below 6.1. Enable strict mode and a separate type check. |
| Interface | tailwindcss and @tailwindcss/vite 4.3.5, shadcn CLI 4.24.1, lucide-react 1.95.0 | Follow the [Vite installation path](https://ui.shadcn.com/docs/installation/vite). Track generated components and dependencies. |
| Data and forms | react-router-dom 7.18.8, @tanstack/react-query 5.108.9, react-hook-form 7.94.0, @hookform/resolvers 7.0.25, zod 4.6.7 | Server cache, form state and validation. Defer Zustand 5.1.1 until genuine cross-page UI state needs it. |
| Zones and trends | react-konva 19.3.2, konva 10.14.0, recharts 3.11.3 | The selected react-konva needs React and DOM ≥19.3. Use react-is matching React. |
| Web quality | vitest 5.1.2, jsdom 31.3.0, @testing-library/react 16.3.3, @testing-library/dom 10.4.2, @playwright/test 1.66.1, eslint 10.17.0, typescript-eslint 8.77.0, prettier 3.10.3 | Node 24.19 meets jsdom's 24.15 minimum for this line, Vitest's Node 24 range and [Vite](https://vite.dev/guide/) requirements. |

## 4 · GPU decision

**Hardware is suitable for a CUDA trial. Acceleration remains unverified.** The 13.1 printed by `nvidia-smi` is driver capability. The current Python probe returned torch CUDA build `None`, CUDA available `False` and device count zero. These readings are consistent with a CPU-only wheel.

1. Driver 592.00 exceeds the [CUDA 13.x driver floor](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html). Prefer the [torch](https://download.pytorch.org/whl/cu130/torch/) and [torchvision](https://download.pytorch.org/whl/cu130/torchvision/) cu130 Windows CPython 3.12 wheels. Both exact releases were listed. Recheck GPU architecture support during a real operation.
2. [ONNX Runtime's version-specific CUDA table](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) pairs 1.30.x PyPI GPU wheels with CUDA 13.0 and cuDNN 9. Verify DLL loading and provider placement with a profiled forward pass. A listed provider alone cannot establish actual GPU use.
3. Test forced CPU with the same approved input and compare boxes, timings and memory. On GPU failure report the cause, release GPU state and attempt a controlled CPU restart. Begin with fixed 640 at batch one. Reduce sampling frequency first. A fixed-size graph cannot be arbitrarily resized.
4. The current Python links SQLite 3.50.4. [SQLite's WAL advisory](https://www.sqlite.org/wal.html#walreset) lists a concurrency bug in that range. Check the new interpreter's linked version. Prefer ≥3.51.3 or a documented fixed backport. Start with rollback journalling and a serialized writer otherwise.

## Reproducing the inventory

PowerShell checks used included `Get-Location`, `Get-ChildItem -Force`, `git status --short`, `Get-Date -Format o`, `Get-TimeZone`, `Get-PSDrive -PSProvider FileSystem`, `Get-Volume -DriveLetter A`, `Get-Command` and `Get-CimInstance` against Win32_OperatingSystem, Win32_Processor, Win32_PhysicalMemory, Win32_VideoController, Win32_PnPEntity and Win32_PnPSignedDriver. The first sandboxed CIM and uv queries lacked access. The repeated host queries succeeded.

```powershell
nvidia-smi --query-gpu=name,driver_version,compute_cap,memory.total,memory.free --format=csv
nvidia-smi
python --version
py -0p
uv --version
uv python list --only-installed --offline
python -m pip --version
python -m pip list --disable-pip-version-check
python -B -c "import sys,sqlite3,torch;print(sys.executable,sqlite3.sqlite_version,torch.__version__,torch.version.cuda,torch.cuda.is_available(),torch.cuda.device_count())"
node --version
node -p "process.release.lts"
npm.cmd --version
git --version
ffmpeg -version
ffprobe -version
```

The Python command reads the existing runtime only. No inference, capture, GPU benchmark, package installation or driver change was attempted.
