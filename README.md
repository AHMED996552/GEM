# GEM
Egyptian Grand Museum Visitor Web Application — AI-powered conversational assistant and museum exploration platform

## UC-12 voice

Voice recognition and playback run locally with faster-whisper, MMS-TTS Arabic and Piper English. They do not need Microsoft/Azure credentials or incur per-request speech API charges. On first use, the backend downloads model weights to `SPEECH_MODELS_DIR`; Docker Compose stores them in its persistent `speech_models` volume. The Arabic MMS-TTS model is licensed CC-BY-NC 4.0, so it is restricted to non-commercial use.
