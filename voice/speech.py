"""Hearing and speaking, all on this computer.
    Vosk(), Sherpa()       two ears with the same functions. hear(samples) -> (the words until now, is the sentence over?)
    Mouth()                say(text) -> (samples, rate)
Samples: numpy float32 from -1 to 1, one channel, 16000 per second."""
import json, re
import numpy as np
from get_models import folder

RATE = 16000
# What both engines write in two words, as Veronica knows it
JOINED = [(r"\bnote pad\b", "notepad"), (r"\bscreen shot\b", "screenshot"), (r"\bblue tooth\b", "bluetooth"), (r"\b(wi fi|wife i|why fi)\b", "wifi"), (r"\b([ap]) m\b", r"\1m")]


def clean(text):
    for old, new in JOINED:
        text = re.sub(old, new, text)
    return text.strip()


class Vosk:
    name = "vosk"

    def __init__(self):
        import vosk
        vosk.SetLogLevel(-1)
        self.ear = vosk.KaldiRecognizer(vosk.Model(str(folder("vosk"))), RATE)

    def hear(self, samples):
        over = self.ear.AcceptWaveform((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
        return (json.loads(self.ear.Result())["text"], True) if over else (json.loads(self.ear.PartialResult())["partial"], False)

    def end(self):
        """No more sound: the last words. Then it is ready for the next sentence"""
        text = json.loads(self.ear.FinalResult())["text"]
        self.ear.Reset()
        return text


class Sherpa:
    name = "sherpa"

    def __init__(self):
        import sherpa_onnx
        f = folder("sherpa")
        part = lambda name, kind=".int8": str(f / f"{name}-epoch-99-avg-1-chunk-16-left-128{kind}.onnx")
        self.ear = sherpa_onnx.OnlineRecognizer.from_transducer(tokens=str(f / "tokens.txt"), encoder=part("encoder"), decoder=part("decoder", ""), joiner=part("joiner"), num_threads=2, sample_rate=RATE,
                                                                decoding_method="modified_beam_search", enable_endpoint_detection=True, rule1_min_trailing_silence=2.4, rule2_min_trailing_silence=0.8, rule3_min_utterance_length=20)
        self.stream = self.ear.create_stream()

    def _text(self):
        while self.ear.is_ready(self.stream):
            self.ear.decode_stream(self.stream)
        return self.ear.get_result(self.stream).strip().lower()          # this model knows only capital letters

    def hear(self, samples):
        self.stream.accept_waveform(RATE, samples)
        text, over = self._text(), self.ear.is_endpoint(self.stream)
        if over:
            self.stream = self.ear.create_stream()
        return text, over

    def end(self):
        self.stream.accept_waveform(RATE, np.zeros(RATE // 2, dtype=np.float32))
        self.stream.input_finished()
        text = self._text()
        self.stream = self.ear.create_stream()
        return text


class Mouth:
    def __init__(self):
        import sherpa_onnx as s
        f = folder("voice")
        voice = s.OfflineTtsVitsModelConfig(model=str(f / "en_US-amy-low.onnx"), tokens=str(f / "tokens.txt"), data_dir=str(f / "espeak-ng-data"))
        self.tts = s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(vits=voice, num_threads=2)))

    def say(self, text):
        sound = self.tts.generate(text, sid=0, speed=1.0)
        return np.array(sound.samples, dtype=np.float32), sound.sample_rate


EARS = {"vosk": Vosk, "sherpa": Sherpa}
