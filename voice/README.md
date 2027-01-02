# Voice test (Windows)

A temporary test on the branch `feature/voice-chat-test`: talk to Veronica and hear her answer, all without internet after the download. It is not part of the app, and **nothing real happens**: it always uses the pretend tools.

| Part | With |
|---|---|
| Hearing | sherpa-onnx (streaming Zipformer, English) or Vosk (small, US English) |
| Speaking | sherpa-onnx with the Piper voice "amy". Vosk can't speak |
| Understanding | The normal way of Veronica: `runner.py` |

## Start

With Python 3.10, in the folder of Veronica:

```
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt -r voice/requirements.txt
venv\Scripts\python voice/get_models.py
venv\Scripts\python voice/voice_chat.py
```

| Option | What it does |
|---|---|
| `--compare` | Both engines hear the same sentence: what they understood, and how long it took |
| `--ear vosk` | Hears with Vosk instead of sherpa-onnx |
| `--echo` | Without Veronica: only repeats what it heard |
| `--quiet` | Writes the answers, does not speak |

Windows must allow it: Settings, Privacy & security, Microphone, "Let desktop apps access your microphone".

`python voice/test_voice.py` tests everything without a microphone: the voice says commands and both engines hear them.

## Good to know

- A step that asks needs the **typed** word yes, as in `ENGINE_RULES.md`. A voice never approves anything.
- The microphone is off while Veronica thinks and speaks. You can't interrupt her.
- Only English. Both models are made for English, not for Hindi.
- sherpa-onnx stays at 1.13.8: version 2 can't speak with the Piper voices any more.
- Before this goes into the app: check the licenses of the voice and of its pronunciation data (espeak-ng).
