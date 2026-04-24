import tempfile
from pathlib import Path

from config import get_openai_client

# TTS voice mapping — different voices for different customer personas
# Azure OpenAI TTS voices: alloy, echo, fable, onyx, nova, shimmer
VOICE_MAP = {
    "default": "onyx",
    "female": "nova",
    "male": "onyx",
}


def speech_to_text(audio_bytes: bytes) -> str:
    """Transcribe audio bytes to text using Azure OpenAI Whisper.

    Args:
        audio_bytes: Raw audio data (WAV format from the recorder).

    Returns:
        Transcribed text string.
    """
    client = get_openai_client()

    # Write to a temp file because the API expects a file-like object with a name
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="en",
            )
        return transcript.text.strip()
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def text_to_speech(text: str, voice: str = "onyx") -> bytes:
    """Convert text to speech using Azure OpenAI TTS.

    Args:
        text: Text to convert to speech.
        voice: Voice name (alloy, echo, fable, onyx, nova, shimmer).

    Returns:
        Audio bytes in MP3 format.
    """
    client = get_openai_client()

    response = client.audio.speech.create(
        model="tts-1",
        voice=voice,
        input=text,
        response_format="mp3",
    )

    # Collect the audio bytes
    audio_bytes = b""
    for chunk in response.iter_bytes():
        audio_bytes += chunk

    return audio_bytes


def get_voice_for_scenario(scenario: dict) -> str:
    """Pick a TTS voice based on the customer persona."""
    name = scenario.get("customer", {}).get("name", "")
    # Simple heuristic based on common name patterns
    female_indicators = [
        "Priya",
        "Aisha",
        "Fatima",
        "Nadia",
        "Samira",
        "Sarah",
        "Maria",
        "Lisa",
        "Anna",
        "Emma",
        "Sofia",
    ]
    for indicator in female_indicators:
        if indicator.lower() in name.lower():
            return VOICE_MAP["female"]
    return VOICE_MAP["male"]
