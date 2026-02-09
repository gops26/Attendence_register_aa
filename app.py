import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import logging
from datetime import date

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO

import config
from models.database import (
    init_db, add_staff, get_staff, get_all_staff, delete_staff,
    get_attendance_by_date, get_attendance_report,
)
from models.voice import process_checkin, process_enrollment
from services import speaker_id, asr

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# --- App setup ---
app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = config.SECRET_KEY
socketio = SocketIO(app)


# --- Startup ---
def initialize():
    """Initialize all subsystems on startup."""
    logger.info("Initializing application...")

    # Database
    init_db()
    logger.info("Database initialized.")

    # Voiceprints directory
    os.makedirs(config.VOICEPRINT_DIR, exist_ok=True)

    # AI models
    speaker_id.init_encoder()
    speaker_id.load_voiceprints()
    asr.init_model()

    staff_count = len(get_all_staff())
    logger.info("Ready. %d staff members registered.", staff_count)


# --- Page routes ---

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/enroll")
def enroll():
    return render_template("enroll.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# --- API: Check-in ---

@app.route("/api/checkin", methods=["POST"])
def api_checkin():
    if "audio" not in request.files:
        return jsonify({"success": False, "message": "No audio file provided."}), 400

    audio_file = request.files["audio"]
    audio_bytes = audio_file.read()

    if not audio_bytes:
        return jsonify({"success": False, "message": "Empty audio file."}), 400

    result = process_checkin(audio_bytes)
    status_code = 200 if result["success"] else 400 if "error" in result.get("message", "").lower() else 200
    return jsonify(result), status_code


# --- API: Enrollment ---

@app.route("/api/enroll", methods=["POST"])
def api_enroll():
    staff_id = request.form.get("staff_id", type=int)
    if not staff_id:
        return jsonify({"success": False, "message": "staff_id is required."}), 400

    staff = get_staff(staff_id)
    if not staff:
        return jsonify({"success": False, "message": "Staff member not found."}), 404

    # Collect audio files (audio_1, audio_2, ..., or audio[])
    audio_list = []
    for key in sorted(request.files.keys()):
        if key.startswith("audio"):
            audio_list.append(request.files[key].read())

    if len(audio_list) < config.MIN_ENROLLMENT_SAMPLES:
        return jsonify({
            "success": False,
            "message": f"Need at least {config.MIN_ENROLLMENT_SAMPLES} voice samples. Got {len(audio_list)}.",
        }), 400

    result = process_enrollment(staff_id, audio_list)
    return jsonify(result)


# --- API: Staff ---

@app.route("/api/staff", methods=["GET"])
def api_get_staff():
    staff = get_all_staff()
    return jsonify([dict(s) for s in staff])


@app.route("/api/staff", methods=["POST"])
def api_add_staff():
    data = request.get_json()
    if not data or not data.get("name") or not data.get("department"):
        return jsonify({"success": False, "message": "name and department are required."}), 400

    name = data["name"].strip()
    department = data["department"].strip()

    if not name or not department:
        return jsonify({"success": False, "message": "name and department cannot be empty."}), 400

    staff_id = add_staff(name, department)
    return jsonify({"success": True, "id": staff_id, "name": name, "department": department}), 201


@app.route("/api/staff/<int:staff_id>", methods=["DELETE"])
def api_delete_staff(staff_id):
    staff = get_staff(staff_id)
    if not staff:
        return jsonify({"success": False, "message": "Staff member not found."}), 404

    # Delete voiceprint file
    if staff["voiceprint_path"]:
        speaker_id.delete_voiceprint(staff["voiceprint_path"])

    # Delete from database (cascades to attendance)
    delete_staff(staff_id)

    # Reload voiceprints
    speaker_id.load_voiceprints()

    return jsonify({"success": True, "message": f"Deleted {staff['name']}."})


# --- API: Attendance ---

@app.route("/api/attendance", methods=["GET"])
def api_get_attendance():
    date_str = request.args.get("date", date.today().isoformat())
    records = get_attendance_by_date(date_str)
    return jsonify([dict(r) for r in records])


@app.route("/api/attendance/report", methods=["GET"])
def api_get_report():
    from_date = request.args.get("from")
    to_date = request.args.get("to")

    if not from_date or not to_date:
        return jsonify({"success": False, "message": "'from' and 'to' date params required."}), 400

    report = get_attendance_report(from_date, to_date)
    return jsonify(report)


# --- Error handlers ---

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Resource not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    return jsonify({"error": "Internal server error"}), 500


# --- Main ---

initialize()

if __name__ == "__main__":
    socketio.run(app, host=config.HOST, port=config.PORT, debug=config.DEBUG)
