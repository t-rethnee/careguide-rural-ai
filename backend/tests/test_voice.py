
from voice_service import transcribe_audio, generate_speech

# =====================================
# Test 1: Speech-to-Text
# =====================================

print("\n========== STT TEST ==========")

audio_path = input("Enter audio file path: ").strip().strip('"')

try:
    with open(audio_path, "rb") as audio_file:
        audio_bytes = audio_file.read()

    # Determine audio MIME type
    if audio_path.lower().endswith(".wav"):
        mime_type = "audio/wav"
    elif audio_path.lower().endswith(".mp3"):
        mime_type = "audio/mpeg"
    elif audio_path.lower().endswith(".webm"):
        mime_type = "audio/webm"
    elif audio_path.lower().endswith(".mp4"):
        mime_type = "audio/mp4"
    else:
        raise ValueError("Unsupported audio format.")

    transcript = transcribe_audio(audio_bytes, mime_type)

    print("\nSTT SUCCESS!")
    print("Transcribed Text:", transcript)

except Exception as e:
    print("\nSTT FAILED!")
    print("Error:", str(e))


# =====================================
# Test 2: Text-to-Speech
# =====================================

print("\n========== TTS TEST ==========")

test_text = "আসসালামু আলাইকুম। আপনার স্বাস্থ্য সম্পর্কে কী জানতে চান?"

try:
    audio_bytes, mime_type = generate_speech(test_text)

    extension = "wav" if "wav" in mime_type else "audio"

    output_path = f"test_response.{extension}"

    with open(output_path, "wb") as audio_file:
        audio_file.write(audio_bytes)

    print("\nTTS SUCCESS!")
    print("Audio saved at:", output_path)
    print("MIME type:", mime_type)

except Exception as e:
    print("\nTTS FAILED!")
    print("Error:", str(e))
