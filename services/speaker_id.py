import os
import logging

import numpy as np
from resemblyzer import VoiceEncoder, preprocess_wav

import config
from models.database import get_all_staff

logger = logging.getLogger(__name__)

_encoder = None
_voiceprints = {}  # {staff_id: np.ndarray}


def init_encoder():
    """Load the Resemblyzer voice encoder model."""
    global _encoder
    logger.info("Loading Resemblyzer voice encoder...")
    _encoder = VoiceEncoder("cpu")
    logger.info("Voice encoder loaded.")


def load_voiceprints():
    """Load all voiceprints from disk into memory."""
    global _voiceprints
    _voiceprints = {}
    staff_list = get_all_staff()
    for staff in staff_list:
        path = staff["voiceprint_path"]
        if path and os.path.exists(path):
            _voiceprints[staff["id"]] = np.load(path)
            logger.info("Loaded voiceprint for %s (id=%d)", staff["name"], staff["id"])
    logger.info("Loaded %d voiceprints total.", len(_voiceprints))


def extract_embedding(audio_path):
    """Extract a 256-dim voice embedding from a 16kHz mono WAV file."""
    wav = preprocess_wav(audio_path)
    return _encoder.embed_utterance(wav)


def _cosine_similarity(a, b):
    """Compute cosine similarity between two vectors."""
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def identify_speaker(audio_path):
    """
    Identify the speaker from the audio file.
    Returns (staff_id, similarity) or (None, best_similarity) if below threshold.
    """
    if not _voiceprints:
        return None, 0.0

    embedding = extract_embedding(audio_path)
    best_id = None
    best_sim = -1.0

    for staff_id, voiceprint in _voiceprints.items():
        sim = _cosine_similarity(embedding, voiceprint)
        if sim > best_sim:
            best_sim = sim
            best_id = staff_id

    if best_sim >= config.CONFIDENCE_THRESHOLD:
        return best_id, best_sim
    return None, best_sim


def create_voiceprint(audio_paths):
    """
    Create an averaged voiceprint from multiple audio files.
    Returns the L2-normalized averaged embedding.
    """
    embeddings = [extract_embedding(path) for path in audio_paths]
    averaged = np.mean(embeddings, axis=0)
    averaged = averaged / np.linalg.norm(averaged)
    return averaged


def save_voiceprint(staff_id, embedding):
    """Save voiceprint as .npy file. Returns the file path."""
    os.makedirs(config.VOICEPRINT_DIR, exist_ok=True)
    filename = f"staff_{staff_id:02d}.npy"
    path = os.path.join(config.VOICEPRINT_DIR, filename)
    np.save(path, embedding)
    return path


def delete_voiceprint(voiceprint_path):
    """Delete a voiceprint file from disk if it exists."""
    if voiceprint_path and os.path.exists(voiceprint_path):
        os.remove(voiceprint_path)
        logger.info("Deleted voiceprint: %s", voiceprint_path)
