import os

# --- Paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "database.db")
VOICEPRINT_DIR = os.path.join(BASE_DIR, "voiceprints")
SCHEMA_PATH = os.path.join(BASE_DIR, "db", "schema.sql")

# --- Speaker Identification ---
CONFIDENCE_THRESHOLD = 0.75
MAX_STAFF = 20

# --- Audio Processing ---
SAMPLE_RATE = 16000
AUDIO_CHANNELS = 1

# --- ASR (Faster Whisper) ---
WHISPER_MODEL_SIZE = "base"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

# --- Enrollment ---
MIN_ENROLLMENT_SAMPLES = 3
MAX_ENROLLMENT_SAMPLES = 5
MIN_SAMPLE_DURATION_SEC = 5

# --- Flask ---
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
DEBUG = os.environ.get("FLASK_DEBUG", "1") == "1"
HOST = "0.0.0.0"
PORT = 5000
