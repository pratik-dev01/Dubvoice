# DubVoice

An AI-powered English-to-Hindi video dubbing pipeline built incrementally in Python.

## Current Progress

| Phase | Stage | Status | Key File(s) |
| --- | --- | --- | --- |
| Phase 1 | Audio Processing (FFmpeg + SoundFile) | Done | `backend/src/audio_info.py`, `backend/audio.wav` |
| Phase 2 | Speech-to-Text (Faster-Whisper) | Done | `backend/src/transcribe.py`, `backend/transcript.json` |
| Phase 3 | Context-Aware Hinglish Translation (`ollama` / `gemini` / `opus-mt`) | Updated | `backend/src/transcript_loader.py`, `backend/src/translate.py`, `backend/translated_transcript.json` |
| Phase 4 | Speech Generation (Hindi TTS, `edge-tts`) | Done | `backend/src/tts.py`, `backend/output/hindi_segments/`, `backend/output/hindi_audio.wav`, `backend/output/audio_metadata.json` |
| Phase 5 | Audio Synchronization (FFmpeg `atempo`) | Done | `backend/src/sync_audio.py`, `backend/output/synchronized_hindi_audio.wav`, `backend/output/sync_report.json` |
| Phase 6 | Video Rendering (FFmpeg + FFprobe) | Done | `backend/src/render_video.py`, `backend/output/dubbed_video.mp4` |
| Phase 7 | FastAPI Backend | Complete | `backend/src/api.py`, `config.py`, `job_manager.py`, `pipeline.py` |
| Phase 8 | Database & Job Management (SQLite + SQLAlchemy) | Complete | `backend/src/database.py`, `models.py`, `job_manager.py`, `backend/dubvoice.db` |
| Phase 9 | Next.js Frontend (App Router + TypeScript + Tailwind) | Complete (run `npm install` locally) | `frontend/` |

## Project Structure

```text
dubvoice/
├── backend/
│   ├── input.mp4                          # Source English video
│   ├── audio.wav                          # Extracted 16 kHz mono WAV (Phase 1)
│   ├── transcript.json                    # English transcript + timestamps (Phase 2)
│   ├── translated_transcript.json         # English + Hindi segments + timestamps (Phase 3)
│   ├── dubvoice.db                        # SQLite database (Phase 8)
│   ├── input/                             # Uploaded source videos (Phase 7 API)
│   ├── output/
│   │   ├── jobs/                          # Per-job isolated outputs (Phase 7 API)
│   │   ├── hindi_segments/                # Per-segment Hindi WAVs (Phase 4)
│   │   │   ├── segment_000.wav
│   │   │   └── ...
│   │   ├── hindi_audio.wav                # Combined Hindi audio (Phase 4)
│   │   ├── audio_metadata.json            # Segment-to-audio metadata (Phase 4)
│   │   ├── synchronized_hindi_audio.wav   # Timeline-aligned Hindi audio (Phase 5)
│   │   ├── sync_report.json               # Timing & speed-factor report (Phase 5)
│   │   └── dubbed_video.mp4               # Final Hindi-dubbed video (Phase 6)
│   ├── src/
│   │   ├── audio_info.py                  # Audio metadata inspection
│   │   ├── transcribe.py                  # Faster-Whisper ASR pipeline
│   │   ├── transcript_loader.py           # Transcript JSON loader & validator
│   │   ├── translate.py                   # Modular EN → HI translator (Opus-MT)
│   │   ├── tts.py                         # Modular Hindi TTS pipeline (edge-tts)
│   │   ├── sync_audio.py                  # Silence trimming & atempo alignment
│   │   ├── render_video.py                # Lossless video copy + AAC muxing
│   │   ├── config.py                      # Configurable paths & upload limits
│   │   ├── pipeline.py                    # End-to-end process_video() orchestrator
│   │   ├── job_manager.py                 # SQLite-backed upload/job manager
│   │   ├── api.py                         # FastAPI REST endpoints
│   │   ├── database.py                    # SQLite + SQLAlchemy engine/session setup
│   │   └── models.py                      # Video & DubbingJob ORM models
│   └── tests/
│       ├── test_api.py
│       ├── test_database_persistence.py
│       ├── test_model_loading.py
│       ├── test_translate_pipeline.py
│       ├── test_tts.py
│       ├── test_sync_audio.py
│       └── test_render_video.py
├── docs/
│   └── ARCHITECTURE.md
├── learninglog.md
└── README.md
```

## Setup

### System Prerequisites
- Python 3.12 (tested on Ubuntu Linux, 16 GB RAM, CPU inference)
- FFmpeg & FFprobe

### Python Environment & Dependencies

```bash
source venv/bin/activate

# Core pipeline dependencies
pip install soundfile numpy faster-whisper "av<19" edge-tts

# Phase 3 translation (CPU-only PyTorch recommended)
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install transformers sentencepiece sacremoses

# Phase 7 & 8 backend/database
pip install fastapi uvicorn python-multipart sqlalchemy httpx
```

> **Compatibility notes:**
> - `av<19` is pinned because `faster-whisper 1.2.1` passes `metadata_errors="ignore"` to `av.open()`, which PyAV 19+ removed.
> - `transformers 5.27.1` drops `weights_only=False` for legacy `.bin` checkpoints on one loading path; `backend/src/translate.py` handles this with a `from_config` + `load_state_dict` fallback for `Helsinki-NLP/opus-mt-en-hi`.

## Running the Pipeline

```bash
source venv/bin/activate

# Phase 2: Speech-to-Text (backend/audio.wav -> backend/transcript.json)
python3 backend/src/transcribe.py

# Phase 3: Translate EN -> Hinglish (default: Ollama qwen2.5:3b)
# Ensure Ollama is running first: ollama serve && ollama pull qwen2.5:3b
python3 backend/src/translate.py

# Or choose a provider explicitly:
DUBVOICE_TRANSLATION_PROVIDER=gemini GEMINI_API_KEY=... python3 backend/src/translate.py
DUBVOICE_TRANSLATION_PROVIDER=opus-mt python3 backend/src/translate.py

# Phase 4: Hindi TTS (backend/translated_transcript.json -> backend/output/hindi_audio.wav)
python3 backend/src/tts.py

# Phase 5: Audio Sync (-> backend/output/synchronized_hindi_audio.wav + sync_report.json)
python3 backend/src/sync_audio.py

# Phase 6: Video Rendering (-> backend/output/dubbed_video.mp4)
python3 backend/src/render_video.py
```

## Running Tests

```bash
python3 -m unittest discover -s backend/tests -v
```

## API Endpoints (Phase 7)

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check backend status |
| `POST` | `/upload` | Upload MP4/MOV/MKV video (chunked, UUID filename, max 500 MB default) |
| `POST` | `/dub/{file_id}` | Start background dubbing job (`202 Accepted`) |
| `GET` | `/status/{job_id}` | Check job status (`pending`, `processing`, `completed`, `failed`), stage, and error |
| `GET` | `/download/{job_id}` | Download final dubbed MP4 once completed |

### Example `curl` Workflow

```bash
# Start the API server
uvicorn backend.src.api:app --reload

# 1. Health check
curl http://127.0.0.1:8000/health

# 2. Upload a video
curl -X POST http://127.0.0.1:8000/upload \
  -F "file=@backend/input.mp4;type=video/mp4"

# 3. Start dubbing (replace <file_id> with returned file_id)
curl -X POST http://127.0.0.1:8000/dub/<file_id>

# 4. Poll job status (replace <job_id> with returned job_id)
curl http://127.0.0.1:8000/status/<job_id>

# 5. Download final video once status is "completed"
curl -OJ http://127.0.0.1:8000/download/<job_id>
```

Configurable environment variables:
- `DUBVOICE_INPUT_DIR` (default: `backend/input`)
- `DUBVOICE_OUTPUT_DIR` (default: `backend/output`)
- `DUBVOICE_JOBS_DIR` (default: `backend/output/jobs`)
- `DUBVOICE_MAX_UPLOAD_MB` (default: `500`)
- `DUBVOICE_DB_PATH` (default: `backend/dubvoice.db`)

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

## Known Notes & Limitations
- **Phase 4 (`edge-tts`)** requires internet access to reach Microsoft's neural TTS endpoint and uses a single voice (`hi-IN-MadhurNeural`, switchable to `hi-IN-SwaraNeural`) rather than voice cloning.
- **Phase 3 (translation providers):**
  - Default **`ollama` (`qwen2.5:3b`)** runs locally/offline (~2.0 GB model), fitting much more comfortably on a 15–16 GB RAM CPU laptop without heavy swap pressure. You can override it via `OLLAMA_MODEL` in `.env` (e.g., `qwen2.5:7b` if you have enough free RAM).
  - Optional **`gemini` (`gemini-2.0-flash`)** requires `GEMINI_API_KEY` and internet access.
  - Legacy **`opus-mt` (`Helsinki-NLP/opus-mt-en-hi`)** translates segment-by-segment without context; fallback is **disabled by default** (`DUBVOICE_ALLOW_TRANSLATION_FALLBACK=false`) and always recorded in `providers_used` / `fallback_used` when enabled.
- **Phase 5 (sync)** uses pure silence in gaps (no background music/SFX mixing yet) and speeds up longer Hindi segments via FFmpeg `atempo` (preserving pitch).
- **Phase 6 (render)** outputs audio-only dubbing (no AI lip sync yet).

## Running the Frontend (Phase 9)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` with FastAPI running on `http://127.0.0.1:8000`.
Configure the API URL in `frontend/.env.local` (`NEXT_PUBLIC_API_BASE_URL`).

## Next Steps
- Install `frontend/` packages, verify live end-to-end dubbing from the browser, and consider Phase 10 (deployment, PostgreSQL + Redis/Celery workers, authentication, and optional lip sync).
