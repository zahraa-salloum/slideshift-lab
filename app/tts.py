"""The voice of the explainer video (video.py): one speak() for every voice.

  mock     silent audio with evenly spaced words. For tests and for a lab with no voice at all.
  windows  the voice built into Windows (System.Speech), run through PowerShell. Works offline.
           It gives no word timings, so they are spread over the audio by the length of each word.
  edge     Microsoft Edge's online voices through the edge-tts package, the free voice Papermorph
           uses. It gives a timing for every word. The narration text is sent to Microsoft.

The text spoken is the narration the checks passed (checks/narration.py), never anything else.
It reaches PowerShell through a file, not the command line, so it can not run as a command.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import tempfile
import wave
from dataclasses import dataclass, field

VOICES = ("mock", "windows", "edge")
EDGE_VOICE = "en-US-AriaNeural"
MOCK_SECONDS_PER_WORD = 0.38       # about 160 words a minute, a calm lecture pace
MOCK_RATE = 8000
WORD = re.compile(r"\S+")


class VoiceError(RuntimeError):
    """The voice could not be made. The message is shown to the lecturer."""


@dataclass
class Speech:
    audio: bytes
    extension: str                                   # "wav" or "mp3"
    duration: float                                  # seconds
    words: list[tuple[str, float, float]] = field(default_factory=list)   # (word, start, end)


def silent_wav(seconds: float, rate: int = MOCK_RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x00\x00" * int(seconds * rate))
    return buffer.getvalue()


def wav_seconds(data: bytes) -> float:
    with wave.open(io.BytesIO(data), "rb") as audio:
        return audio.getnframes() / float(audio.getframerate() or 1)


def spread(text: str, duration: float, lead: float = 0.0) -> list[tuple[str, float, float]]:
    """Word timings when the voice gives none: each word gets time in proportion to its length."""
    words = WORD.findall(text)
    if not words:
        return []
    weights = [len(word) + 2 for word in words]          # the +2 stands for the pause between words
    unit = max(duration - lead, 0.0) / sum(weights)
    timings, at = [], lead
    for word, weight in zip(words, weights):
        timings.append((word, round(at, 3), round(at + weight * unit, 3)))
        at += weight * unit
    return timings


def _mock(text: str) -> Speech:
    count = max(1, len(WORD.findall(text)))
    duration = round(count * MOCK_SECONDS_PER_WORD + 0.4, 3)
    return Speech(silent_wav(duration), "wav", duration, spread(text, duration - 0.2, 0.2))


_WINDOWS_SCRIPT = r"""
param([string]$In, [string]$Out)
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.Rate = 0
$voice.SetOutputToWaveFile($Out)
$voice.Speak([System.IO.File]::ReadAllText($In, [System.Text.Encoding]::UTF8))
$voice.Dispose()
"""


def _windows(text: str) -> Speech:
    if os.name != "nt":
        raise VoiceError("The Windows voice only works on Windows. Choose another voice.")
    with tempfile.TemporaryDirectory() as folder:
        script, source, target = (os.path.join(folder, name) for name in ("say.ps1", "text.txt", "voice.wav"))
        with open(script, "w", encoding="utf-8") as handle:
            handle.write(_WINDOWS_SCRIPT)
        with open(source, "w", encoding="utf-8") as handle:
            handle.write(text)
        try:
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-File", script, "-In", source, "-Out", target],
                           check=True, capture_output=True, timeout=120)
            with open(target, "rb") as handle:
                audio = handle.read()
        except (OSError, subprocess.SubprocessError) as error:
            raise VoiceError(f"The Windows voice could not speak ({type(error).__name__}).") from error
    duration = wav_seconds(audio)
    return Speech(audio, "wav", duration, spread(text, duration))


def _edge(text: str, voice: str) -> Speech:
    try:
        import edge_tts
    except ImportError:
        raise VoiceError("The Edge voice needs the edge-tts package (pip install edge-tts).") from None
    import asyncio

    async def collect() -> tuple[bytes, list[tuple[str, float, float]]]:
        try:
            talk = edge_tts.Communicate(text, voice, boundary="WordBoundary")
        except TypeError:                                   # versions before 7 always send word timings
            talk = edge_tts.Communicate(text, voice)
        audio, words = bytearray(), []
        async for chunk in talk.stream():
            if chunk["type"] == "audio":
                audio += chunk["data"]
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7                # 100 nanosecond units
                words.append((chunk["text"], round(start, 3), round(start + chunk["duration"] / 1e7, 3)))
        return bytes(audio), words

    try:
        audio, words = asyncio.run(collect())
    except Exception as error:  # noqa: BLE001 - no network, a refused request, a changed service
        raise VoiceError(f"The Edge voice could not be reached ({type(error).__name__}).") from error
    if not audio:
        raise VoiceError("The Edge voice sent no audio.")
    duration = words[-1][2] + 0.3 if words else len(WORD.findall(text)) * MOCK_SECONDS_PER_WORD
    return Speech(audio, "mp3", round(duration, 3), words)


def speak(text: str, voice: str) -> Speech:
    """The narration of one scene as audio, with a timing for each word. Raises VoiceError."""
    text = " ".join(str(text).split())
    if not text:
        raise VoiceError("There is nothing to say.")
    if voice == "mock":
        return _mock(text)
    if voice == "windows":
        return _windows(text)
    if voice == "edge":
        return _edge(text, EDGE_VOICE)
    raise VoiceError(f"Unknown voice {voice!r}. Choose one of {', '.join(VOICES)}.")
