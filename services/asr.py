import logging

from faster_whisper import WhisperModel

import config

logger = logging.getLogger(__name__)

_model = None


def init_model():
    """Load the Faster Whisper model. Downloads on first run (~1 GB for 'base')."""
    global _model
    logger.info(
        "Loading Faster Whisper model '%s' on %s...",
        config.WHISPER_MODEL_SIZE,
        config.WHISPER_DEVICE,
    )
    _model = WhisperModel(
        config.WHISPER_MODEL_SIZE,
        device=config.WHISPER_DEVICE,
        compute_type=config.WHISPER_COMPUTE_TYPE,
    )
    logger.info("Whisper model loaded.")


def transcribe(audio_path):
    """Transcribe the audio file. Returns the full transcript as a string."""
    segments, _info = _model.transcribe(audio_path, beam_size=5)
    text = " ".join(segment.text.strip() for segment in segments)
    return text
