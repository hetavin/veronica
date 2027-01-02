"""A test: talk to Veronica. Nothing real happens, it always uses the pretend tools.
    python voice/voice_chat.py                  hears with sherpa-onnx, answers with a voice
    python voice/voice_chat.py --ear vosk       hears with Vosk
    python voice/voice_chat.py --compare        both engines hear the same sentence: what they understood and how long it took
    python voice/voice_chat.py --echo           without Veronica: only repeats what it heard
    python voice/voice_chat.py --quiet          writes the answers, does not speak
Ctrl + C ends it. A step that asks needs the typed word yes (ENGINE_RULES.md, c): a voice never approves anything."""
import argparse, queue, sys, tempfile, threading, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))                     # the files of Veronica
from speech import EARS, RATE, Mouth, clean

BLOCK = RATE // 10                                           # 0.1 s of sound
YES = ("yes", "haan")


class Microphone:
    """for block in microphone: ... While it is off, everything is thrown away, so Veronica does not hear herself"""

    def __init__(self):
        import sounddevice
        self.blocks, self.on = queue.Queue(), True
        self.stream = sounddevice.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=self._block)
        self.stream.start()

    def _block(self, data, frames, when, status):
        if self.on:
            self.blocks.put(data[:, 0].copy())

    def __iter__(self):
        while True:
            try:
                yield self.blocks.get(timeout=0.5)           # with a limit, so Ctrl + C works on Windows
            except queue.Empty:
                pass

    def off(self):
        self.on = False

    def again(self):
        while not self.blocks.empty():
            self.blocks.get_nowait()
        self.on = True


class Keyboard:
    """The answers at the steps. Only a line that was typed after the question was visible for 1 second counts"""

    def __init__(self, lines=None, wait=120):
        self.lines, self.wait = queue.Queue(), wait
        threading.Thread(target=self._read, args=(lines or sys.stdin,), daemon=True).start()

    def _read(self, lines):
        for line in lines:
            self.lines.put((time.monotonic(), line.strip().lower()))

    def ask(self, q):
        """For the engine: True only for the full word. With choices: the number of the choice, the first is 0. None: no answer"""
        names, start = q.get("choices"), time.monotonic()
        print(f"\n  ? {q['question']}")
        for i, name in enumerate(names or [], 1):
            print(f"    {i}  {name}")
        print("    Type a number, or no:" if names else "    Type yes to do it, or no:", flush=True)
        while (left := start + self.wait - time.monotonic()) > 0:
            try:
                when, text = self.lines.get(timeout=left)
            except queue.Empty:
                break
            if when < start + 1:
                continue
            if names:
                return int(text) - 1 if text.isdecimal() and 1 <= int(text) <= len(names) else None
            return text in YES
        return None


class Veronica:
    """The real way from a sentence to a plan, with pretend tools. Its data is in a folder that is deleted at the end"""

    def __init__(self, ask):
        from viper_nlu import CommandModel
        from pretend import Pretend
        from runner import Runner
        self.box = tempfile.TemporaryDirectory(prefix="veronica_voice_", ignore_cleanup_errors=True)
        folder = Path(self.box.name)
        self.world = Pretend(folder / "pretend")
        self.runner = Runner(CommandModel(), folder / "engine", ask, tools=self.world.tools, front=lambda: None)
        self.open = False                                    # is the next sentence an answer to her question?

    def answer(self, text):
        a = self.runner.reply(text) if self.open else self.runner.command(text)
        self.open = a["kind"] == "question"
        return a["question"] if self.open else a["say"]


def sentences(ear, blocks, show=lambda text: None):
    """Every sentence that the ear hears"""
    for block in blocks:
        text, over = ear.hear(block)
        if over and text:
            yield clean(text)
        elif text:
            show(text)


def line(text):
    print("\r  ... " + text[-70:].ljust(70), end="", flush=True)


def chat(ear, mic, answer, speak):
    for text in sentences(ear, mic, line):
        print("\r" + f"You:      {text}".ljust(78))
        mic.off()
        try:
            say = answer(text)
            print(f"Veronica: {say}", flush=True)
            speak(say)
        finally:
            ear.end()                                        # nothing of the old sound stays in it
            mic.again()


def heard(ear, sound):
    """(the words, the seconds it took) for sound that is already complete"""
    start, out = time.perf_counter(), []
    for i in range(0, len(sound), BLOCK):
        text, over = ear.hear(sound[i:i + BLOCK])
        if over:
            out.append(text)
    out.append(ear.end())
    return clean(" ".join(t for t in out if t)), time.perf_counter() - start


def compare(ears, mic):
    kept = []

    def keep():
        for block in mic:
            kept.append(block)
            yield block
    for _ in sentences(ears[0], keep(), line):               # the first one only finds the end of the sentence
        mic.off()
        sound = np.concatenate(kept)
        ears[0].end()
        print("\r" + f"{len(sound) / RATE:.1f} s of sound".ljust(78))
        for ear in ears:
            text, seconds = heard(ear, sound)
            print(f"  {ear.name:7} {seconds * 1000:5.0f} ms  {text}", flush=True)
        kept.clear()
        mic.again()


def player():
    import sounddevice
    mouth = Mouth()

    def speak(text):
        sound, rate = mouth.say(text)
        sounddevice.play(sound, rate)
        sounddevice.wait()
    return speak


def main():
    p = argparse.ArgumentParser(description="Talk to Veronica. A test, nothing real happens")
    p.add_argument("--ear", choices=EARS, default="sherpa")
    for name in ("compare", "echo", "quiet"):
        p.add_argument("--" + name, action="store_true")
    a = p.parse_args()
    print("Loading ...", flush=True)
    try:
        if a.compare:
            ears = [EARS[n]() for n in ("sherpa", "vosk")]
            mic = Microphone()
            print("Say a sentence. Ctrl + C ends it.")
            return compare(ears, mic)
        ear = EARS[a.ear]()
        speak = (lambda text: None) if a.quiet else player()
        answer = (lambda text: text) if a.echo else Veronica(Keyboard().ask).answer
        mic = Microphone()
        print(f"Say a command, for example: set the volume to thirty. ({a.ear}, pretend only, Ctrl + C ends it)")
        chat(ear, mic, answer, speak)
    except KeyboardInterrupt:
        print("\nBye.")


if __name__ == "__main__":
    main()
