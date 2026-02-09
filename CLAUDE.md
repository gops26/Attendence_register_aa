# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A **staff attendance system** that uses **voice recognition** to identify employees and log their entry timestamps. Staff members speak into a microphone, the system identifies *who* is speaking by their voiceprint, and automatically records their check-in time. Designed for **20 staff members**.

Two core AI capabilities:
1. **Speaker Identification** — distinguish which of the 20 enrolled staff members is speaking
2. **ASR (Automatic Speech Recognition)** — transcribe what they said as confirmation (e.g., "Good morning", their name)

## Tech Stack

- **Language:** Python 3.10+
- **Web Framework:** Flask (with Flask-SocketIO for real-time mic streaming)
- **ASR Model:** Faster Whisper (`faster-whisper` package) — CTranslate2-based reimplementation of Whisper, ~4x faster and lower memory than OpenAI Whisper, runs locally, no API key needed
- **Speaker Identification:** Resemblyzer — generates voice embeddings (d-vectors) to match speakers against enrolled voiceprints
- **Database:** SQLite via Python's built-in `sqlite3`
- **Frontend:** HTML, CSS, JavaScript (vanilla) — served by Flask
- **Audio:** Browser MediaRecorder API records audio → sent to Python backend for processing

## Architecture

```
attendenceproject/
├── app.py                    # Flask app entry point, route definitions
├── requirements.txt          # Python dependencies
├── config.py                 # App configuration (thresholds, paths)
├── database.db               # SQLite file (auto-created)
│
├── models/
│   ├── database.py           # DB schema init, query helpers
│   └── voice.py              # Speaker enrollment & identification logic
│
├── services/
│   ├── asr.py                # Whisper model loading & transcription
│   └── speaker_id.py         # Resemblyzer embedding extraction & comparison
│
├── voiceprints/              # Stored .npy voice embeddings per staff member
│   ├── staff_01.npy
│   └── ...
│
├── static/
│   ├── style.css
│   └── app.js                # Mic recording, WebSocket/fetch to backend
│
├── templates/
│   ├── index.html            # Main check-in page (mic button, live log)
│   ├── enroll.html           # Voice enrollment page for new staff
│   └── dashboard.html        # Admin view — attendance logs, reports
│
└── db/
    └── schema.sql            # Table definitions
```

## Database Schema

**Three tables:**

- **`staff`** — `id`, `name`, `department`, `voiceprint_path`, `created_at`
- **`attendance`** — `id`, `staff_id` (FK), `timestamp` (full datetime), `transcript` (what ASR heard), `confidence` (speaker match score)
- **`sessions`** — `id`, `date`, `started_at`, `ended_at` (tracks each attendance session window)

Unique constraint on `(staff_id, date)` in attendance to prevent duplicate check-ins per day.

## Core Flow

### Enrollment (one-time per staff member)
1. Admin opens `/enroll`, enters staff name and department
2. Staff member records 3–5 voice samples (~10 seconds each)
3. Backend extracts voice embeddings using Resemblyzer, averages them into a single voiceprint
4. Voiceprint saved as `.npy` file; staff record saved in DB

### Daily Check-in
1. Staff member opens the main page or approaches a shared kiosk
2. Clicks the mic button and speaks (says their name, greeting, etc.)
3. Browser records audio (WAV/WebM), sends it to the backend via POST
4. Backend pipeline:
   - **Resemblyzer** extracts a voice embedding from the audio
   - Compares it against all 20 stored voiceprints using cosine similarity
   - Best match above the confidence threshold → staff member identified
   - **Whisper** transcribes the audio as a confirmation log
5. Entry logged in `attendance` with full timestamp and confidence score
6. Frontend updates in real-time to show "✓ [Name] checked in at [time]"

## API Routes

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/` | Main check-in page |
| GET | `/enroll` | Staff enrollment page |
| GET | `/dashboard` | Admin attendance dashboard |
| POST | `/api/checkin` | Upload audio → identify speaker → log entry |
| POST | `/api/enroll` | Upload voice samples → create voiceprint |
| GET | `/api/staff` | List all staff |
| POST | `/api/staff` | Add staff member |
| DELETE | `/api/staff/<id>` | Remove staff member and their voiceprint |
| GET | `/api/attendance?date=` | Get attendance log for a date |
| GET | `/api/attendance/report?from=&to=` | Attendance summary over date range |

## Build & Run Commands

```bash
python -m venv venv                  # Create virtual environment
source venv/bin/activate             # Activate (Linux/Mac)
venv\Scripts\activate                # Activate (Windows)

pip install -r requirements.txt      # Install dependencies
python app.py                        # Run dev server on http://localhost:5000
```

## Key Dependencies

```
flask
flask-socketio
openai-whisper
resemblyzer
numpy
torch
soundfile
```

- **Whisper** will download a model on first run (~1 GB for `base`, ~2.9 GB for `medium`). Use `base` for speed or `small` for a balance of accuracy and performance.
- **Resemblyzer** uses a pretrained speaker encoder (~17 MB). No training needed.
- **torch** is required by both Whisper and Resemblyzer. CPU-only is fine for 20 users.

## Key Implementation Notes

- **Confidence threshold**: A cosine similarity of **≥ 0.75** between the incoming voice and a stored voiceprint is a reasonable starting threshold for positive identification. Tune based on testing.
- **Audio format**: Browser records as WebM (Opus); backend should convert to 16kHz mono WAV before feeding to Whisper/Resemblyzer. Use `soundfile` or `pydub` for conversion.
- **20-user scale**: Both Whisper and Resemblyzer run fast enough on CPU for 20 users. No GPU required. Comparison against 20 voiceprints takes <100ms.
- **Voiceprint storage**: Stored as NumPy `.npy` files (one per staff member, ~2 KB each). Loaded into memory on app startup for fast comparison.
- **Re-enrollment**: If recognition accuracy drops for a staff member, re-enroll with fresh samples to update the voiceprint.
- **Timestamps**: All timestamps stored in the DB as ISO 8601 with timezone (`YYYY-MM-DDTHH:MM:SS+offset`). Display in local time on the frontend.
