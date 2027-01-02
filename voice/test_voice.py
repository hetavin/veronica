"""python voice/test_voice.py               without a microphone: the voice says commands, both engines hear them, Veronica pretends to do them
python voice/test_voice.py sherpa        only this engine
python voice/test_voice.py --no-runner   without Veronica itself, it runs only on Windows and Mac"""
import difflib, sys, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speech import EARS, RATE, Mouth, clean
from test_count import Count
from voice_chat import BLOCK, Keyboard, Veronica, chat, heard

count = Count("voice")
ok = count.ok
# what the voice says, what should be heard
SAID = [(t, t) for t in ("open notepad", "set the volume to thirty", "take a screenshot", "open notepad and set the volume to twenty five", "what is the time", "play the next song", "turn off wifi", "wake me up at seven am", "set a timer for ten minutes", "open chrome")]
LEAST = 0.7                                                  # so many of the words must be right, over all sentences


def sound_of(mouth, text):
    sound, rate = mouth.say(text)
    assert rate == RATE
    return np.concatenate([np.zeros(RATE // 2, np.float32), sound, np.zeros(RATE * 3 // 2, np.float32)])


class Sound:
    """A microphone that plays a finished sound"""

    def __init__(self, *sounds):
        self.sound, self.was_off = np.concatenate(sounds), 0

    def __iter__(self):
        for i in range(0, len(self.sound), BLOCK):
            yield self.sound[i:i + BLOCK]

    def off(self):
        self.was_off += 1

    def again(self):
        pass


def lines_later(*lines):
    for wait, text in lines:
        time.sleep(wait)
        yield text


def keyboard():
    ask = lambda q, *lines: Keyboard(lines_later(*lines), wait=2).ask(q)
    q = {"question": "Delete it?"}
    ok(ask(q, (1.2, "yes")) is True, "the full word yes")
    ok(ask(q, (1.2, "y")) is False, "y is not enough")
    ok(ask(q, (0, "yes")) is None, "a yes in the first second does not count, and no answer is no yes")
    ok(ask({**q, "choices": ["a", "b"]}, (1.2, "2")) == 1, "the second choice")
    ok(ask({**q, "choices": ["a", "b"]}, (1.2, "3")) is None, "a number that is not there")


def engine(name, sounds):
    start = time.perf_counter()
    ear, right, words, used, long = EARS[name](), 0, 0, 0.0, 0.0
    loading = time.perf_counter() - start
    for (said, want), sound in zip(SAID, sounds):
        text, seconds = heard(ear, sound)
        a, b = want.split(), text.split()
        right += sum(m.size for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks())
        words, used, long = words + len(a), used + seconds, long + len(sound) / RATE
        print(f"   {name:7} {seconds * 1000:5.0f} ms  {said}  ->  {text}", flush=True)
    print(f"   {name}: {right} of {words} words right, loaded in {loading:.1f} s, {used / long:.3f} s of work for 1 s of sound\n", flush=True)
    ok(right / words >= LEAST, f"{name} hears at least {LEAST:.0%} of the words")
    ok(used < long, f"{name} is faster than the speech")
    got, spoken = [], []
    mic = Sound(sounds[1], sounds[4])
    chat(ear, mic, lambda text: got.append(text) or "I heard " + text, spoken.append)
    ok(len(got) == 2 and "volume" in got[0] and "time" in got[1], f"{name}: two sentences one after the other: {got}")
    ok(mic.was_off == 2 and len(spoken) == 2, f"{name}: the microphone is off for each answer")
    return ear


def veronica(ears, sounds):
    asked = []
    v = Veronica(lambda q: asked.append(q["question"]))      # no answer
    for ear in ears:
        v.world.volume = 50
        text, _ = heard(ear, sounds[1])
        say = v.answer(text)
        print(f"   {ear.name}: {text}  ->  {say}", flush=True)
        ok(v.world.volume == 30 and "30" in say and not v.open, f"{ear.name}: from the voice to the volume of the pretend world")
    say = v.answer("restart my pc")
    ok(len(asked) == 1, f"a risky step asks at the keyboard: {asked}, {say}")
    v.box.cleanup()


if __name__ == "__main__":
    names = [n for n in sys.argv[1:] if n in EARS] or list(EARS)
    ok(clean("open note pad at seven a m") == "open notepad at seven am", "words in two parts")
    keyboard()
    mouth = Mouth()
    sounds = [sound_of(mouth, said) for said, _ in SAID]
    ears = [engine(n, sounds) for n in names]
    if "--no-runner" not in sys.argv:
        veronica(ears, sounds)
    sys.exit(bool(count.end()))
