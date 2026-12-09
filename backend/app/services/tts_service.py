"""Text-to-Speech (TTS) audio fallback service using gTTS for Kannada and English."""

from __future__ import annotations

import io
from gtts import gTTS


def synthesize_speech_mp3(text: str, language: str = "en") -> bytes:
    """Generate MP3 audio bytes using gTTS (requires internet on server)."""
    lang_code = "kn" if language == "kn" else "en"
    tts = gTTS(text=text, lang=lang_code, slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return buf.read()
