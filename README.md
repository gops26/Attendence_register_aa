# Voice Attendance System

A staff attendance system that uses voice recognition to identify employees and log their check-in timestamps. Staff members speak into a microphone, the system identifies who is speaking by their voiceprint, and automatically records their attendance. Designed for up to 20 staff members.

## Features

- **Voice-based check-in** -- speaker identification via voiceprint matching (cosine similarity)
- **Voice enrollment** -- record 3-5 samples per staff member to create a unique voiceprint
- **Speech transcription** -- logs what the speaker said as confirmation
- **Duplicate prevention** -- one check-in per staff member per day
- **Admin dashboard** -- view daily attendance and generate reports by date range
- **Runs locally** -- no external APIs or cloud services required

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Flask, Flask-SocketIO |
| Speaker ID | Resemblyzer (d-vector embeddings) |
| ASR | Faster Whisper (CTranslate2-based) |
| Database | SQLite |
| Frontend | HTML, CSS, vanilla JavaScript |
| Audio Capture | Browser MediaRecorder API |
| Production Server | Gunicorn + Eventlet |

## Project Structure

```
attendenceproject/
├── app.py                # Flask app entry point and route definitions
├── config.py             # Configuration (thresholds, paths, model settings)
├── requirements.txt      # Python dependencies
├── Dockerfile            # Container build
├── database.db           # SQLite file (auto-created on first run)
│
├── models/
│   ├── database.py       # DB schema init and query helpers
│   └── voice.py          # Audio conversion, enrollment and check-in pipelines
│
├── services/
│   ├── asr.py            # Whisper model loading and transcription
│   └── speaker_id.py     # Resemblyzer embedding extraction and comparison
│
├── voiceprints/          # Stored .npy voice embeddings per staff member
├── templates/            # HTML pages (index, enroll, dashboard)
├── static/               # CSS and JavaScript
└── db/
    └── schema.sql        # Table definitions
```

## Setup

### Prerequisites

- Python 3.10+
- FFmpeg (required by pydub for audio format conversion)

### Install and Run

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Run the development server
python app.py
```

The app will be available at **http://localhost:5000**.

On first run, Whisper downloads its model (~1 GB for `base`) and Resemblyzer downloads its speaker encoder (~17 MB).

### Docker

```bash
docker build -t voice-attendance .
docker run -p 5000:5000 voice-attendance
```

## How It Works

### Enrollment (one-time per staff member)

1. Open `/enroll`, enter staff name and department
2. Record 3-5 voice samples (~10 seconds each)
3. Backend extracts voice embeddings with Resemblyzer and averages them into a single voiceprint
4. Voiceprint saved as a `.npy` file; staff record saved in the database

### Daily Check-in

1. Open the main page and click the mic button
2. Speak naturally (say your name, a greeting, etc.)
3. Backend identifies the speaker by comparing the voice embedding against all stored voiceprints
4. If the best match is above the confidence threshold (0.75), attendance is logged
5. Whisper transcribes the audio as a confirmation log

## API Endpoints

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/` | Main check-in page |
| GET | `/enroll` | Staff enrollment page |
| GET | `/dashboard` | Admin attendance dashboard |
| POST | `/api/checkin` | Upload audio, identify speaker, log attendance |
| POST | `/api/enroll` | Upload voice samples, create voiceprint |
| GET | `/api/staff` | List all staff |
| POST | `/api/staff` | Add a staff member |
| DELETE | `/api/staff/<id>` | Remove a staff member and their voiceprint |
| GET | `/api/attendance?date=` | Attendance log for a date |
| GET | `/api/attendance/report?from=&to=` | Attendance summary over a date range |

## Configuration

Key settings in `config.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `CONFIDENCE_THRESHOLD` | 0.75 | Minimum cosine similarity for positive speaker identification |
| `WHISPER_MODEL_SIZE` | `base` | Whisper model size (`base`, `small`, `medium`) |
| `MIN_ENROLLMENT_SAMPLES` | 3 | Minimum voice samples required for enrollment |
| `SAMPLE_RATE` | 16000 | Audio sample rate in Hz |
| `MAX_STAFF` | 20 | Maximum number of enrolled staff members |
