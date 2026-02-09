import io
import os
import tempfile
import logging
from datetime import datetime

from pydub import AudioSegment

import config
from models.database import get_staff, log_attendance, update_staff_voiceprint
from services import speaker_id, asr

logger = logging.getLogger(__name__)


def convert_audio(input_bytes, input_format="webm"):
    """
    Convert raw audio bytes (WebM/Opus from browser) to 16kHz mono WAV.
    Returns the path to a temporary WAV file. Caller must delete it.
    """
    audio = AudioSegment.from_file(io.BytesIO(input_bytes), format=input_format)
    audio = audio.set_frame_rate(config.SAMPLE_RATE).set_channels(config.AUDIO_CHANNELS).set_sample_width(2)

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    audio.export(tmp.name, format="wav")
    tmp.close()
    return tmp.name


def process_checkin(audio_bytes):
    """
    Full check-in pipeline:
    1. Convert audio to WAV
    2. Identify speaker via voiceprint
    3. Transcribe speech
    4. Log attendance
    Returns a result dict.
    """
    if not audio_bytes:
        return {"success": False, "message": "No audio data received."}

    wav_path = None
    try:
        wav_path = convert_audio(audio_bytes)

        # Check audio duration
        audio = AudioSegment.from_wav(wav_path)
        if len(audio) < 1000:  # less than 1 second
            return {"success": False, "message": "Audio too short. Please speak for at least 3 seconds."}

        # Identify speaker
        staff_id, confidence = speaker_id.identify_speaker(wav_path)
        if staff_id is None:
            return {
                "success": False,
                "message": "Speaker not recognized.",
                "confidence": round(confidence, 3),
            }

        # Transcribe
        transcript = asr.transcribe(wav_path)

        # Get staff info
        staff = get_staff(staff_id)
        timestamp = datetime.now().astimezone().isoformat()

        # Log attendance
        entry_id = log_attendance(staff_id, timestamp, transcript, confidence)
        if entry_id is None:
            return {
                "success": False,
                "message": "Already checked in today.",
                "staff_name": staff["name"],
                "already_checked_in": True,
            }

        return {
            "success": True,
            "staff_id": staff_id,
            "staff_name": staff["name"],
            "department": staff["department"],
            "confidence": round(confidence, 3),
            "transcript": transcript,
            "timestamp": timestamp,
        }

    except Exception as e:
        logger.exception("Check-in processing failed")
        return {"success": False, "message": f"Processing error: {str(e)}"}
    finally:
        if wav_path and os.path.exists(wav_path):
            os.remove(wav_path)


def process_enrollment(staff_id, audio_bytes_list):
    """
    Enrollment pipeline:
    1. Convert each audio clip to WAV
    2. Create averaged voiceprint
    3. Save voiceprint file
    4. Update staff record with voiceprint path
    5. Reload voiceprints in memory
    Returns a result dict.
    """
    staff = get_staff(staff_id)
    if not staff:
        return {"success": False, "message": "Staff member not found."}

    if len(audio_bytes_list) < config.MIN_ENROLLMENT_SAMPLES:
        return {
            "success": False,
            "message": f"Need at least {config.MIN_ENROLLMENT_SAMPLES} voice samples.",
        }

    wav_paths = []
    try:
        # Convert all clips
        for audio_bytes in audio_bytes_list:
            wav_paths.append(convert_audio(audio_bytes))

        # Create and save voiceprint
        embedding = speaker_id.create_voiceprint(wav_paths)
        voiceprint_path = speaker_id.save_voiceprint(staff_id, embedding)

        # Update database
        update_staff_voiceprint(staff_id, voiceprint_path)

        # Reload voiceprints into memory
        speaker_id.load_voiceprints()

        return {
            "success": True,
            "staff_name": staff["name"],
            "message": f"Voiceprint enrolled for {staff['name']}.",
        }

    except Exception as e:
        logger.exception("Enrollment processing failed")
        return {"success": False, "message": f"Enrollment error: {str(e)}"}
    finally:
        for path in wav_paths:
            if os.path.exists(path):
                os.remove(path)
