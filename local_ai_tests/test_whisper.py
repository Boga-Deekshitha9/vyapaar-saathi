
from faster_whisper import WhisperModel

print("Loading Whisper base model...")

model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8"
)

audio_file = "local_ai_tests/test_audio.wav"

print("Transcribing audio...")

segments, info = model.transcribe(
    audio_file,
    beam_size=1
)

print("Detected language:", info.language)
print("Transcription:")

for segment in segments:
    print(segment.text)

print("Transcription completed.")
