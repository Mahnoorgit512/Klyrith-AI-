
import logging
import os
import tempfile

from pathlib import Path

from faster_whisper import WhisperModel


logger = logging.getLogger(__name__)


# =========================================================
# WHISPER CONFIGURATION
# =========================================================

MODEL_SIZE = "base"
DEVICE = "cpu"
COMPUTE_TYPE = "int8"

MAX_AUDIO_SIZE = 20 * 1024 * 1024

SUPPORTED_AUDIO_FORMATS = {
    ".wav",
    ".mp3",
    ".m4a",
    ".webm",
    ".ogg",
    ".flac"
}


# =========================================================
# MODEL MANAGEMENT
# =========================================================

_whisper_model = None


def get_whisper_model():
    """
    Load Whisper once and reuse the model.
    """

    global _whisper_model

    if _whisper_model is None:

        logger.info(
            "Loading Faster-Whisper model: %s",
            MODEL_SIZE
        )

        _whisper_model = WhisperModel(
            MODEL_SIZE,
            device=DEVICE,
            compute_type=COMPUTE_TYPE
        )

        logger.info(
            "Faster-Whisper model loaded successfully."
        )

    return _whisper_model


# =========================================================
# AUDIO VALIDATION
# =========================================================

def validate_audio(audio_content, file_name):

    if not isinstance(audio_content, bytes) or not audio_content:
        raise ValueError("Audio content cannot be empty.")

    if len(audio_content) > MAX_AUDIO_SIZE:
        raise ValueError(
            "Audio file exceeds the maximum allowed size of 20 MB."
        )

    if not isinstance(file_name, str) or not file_name.strip():
        raise ValueError("A valid audio filename is required.")

    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_AUDIO_FORMATS:
        raise ValueError(
            "Unsupported audio format. "
            "Upload WAV, MP3, M4A, WEBM, OGG, or FLAC."
        )

    return extension


# =========================================================
# AUDIO TRANSCRIPTION
# =========================================================

def transcribe_audio(audio_content, file_name):
    """
    Transcribe uploaded audio using local Faster-Whisper.

    Language detection is automatic.

    Returns:
        {
            "text": str,
            "language": str,
            "language_probability": float,
            "duration": float
        }
    """

    extension = validate_audio(
        audio_content=audio_content,
        file_name=file_name
    )

    temporary_path = None

    try:

        # Save uploaded audio temporarily.
        # The original upload is not permanently stored.

        with tempfile.NamedTemporaryFile(
            suffix=extension,
            delete=False
        ) as temporary_file:

            temporary_file.write(audio_content)

            temporary_path = temporary_file.name

        model = get_whisper_model()

        segments, information = model.transcribe(
            temporary_path,
            beam_size=5,
            vad_filter=True
        )

        transcription_parts = []

        for segment in segments:

            segment_text = segment.text.strip()

            if segment_text:
                transcription_parts.append(segment_text)

        transcription = " ".join(
            transcription_parts
        ).strip()

        if not transcription:
            raise ValueError(
                "No speech could be recognized in the audio."
            )

        return {
            "text": transcription,
            "language": information.language,
            "language_probability": round(
                float(information.language_probability),
                4
            ),
            "duration": round(
                float(information.duration),
                2
            )
        }

    except ValueError:
        raise

    except Exception as error:

        logger.exception(
            "Audio transcription failed."
        )

        raise RuntimeError(
            "Unable to transcribe the uploaded audio."
        ) from error

    finally:

        # Always remove temporary audio files.

        if temporary_path and os.path.exists(temporary_path):

            try:
                os.remove(temporary_path)

            except OSError:

                logger.warning(
                    "Could not remove temporary audio file."
                )
