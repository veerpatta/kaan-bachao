"""
KAAN BACHAO - THE BRAIN (backend)

This file does all the thinking. It has no buttons.
app.py (the face) calls these functions.

It has 3 parts:
  PART 1  Sound meter   - how loud is it, and for how long is it safe?
  PART 2  Hearing check - the "digits in noise" test (idea from WHO's hearWHO app)
  PART 3  Memory        - save results in a small file on this laptop

No AI and no internet are needed. Every rule here is a simple maths rule
that I can explain.
"""

import datetime
import io
import json
import os
import random
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SOUNDS_FOLDER = os.path.join(HERE, "sounds")
DATA_FILE = os.path.join(HERE, "data", "results.json")

RATE = 16000          # samples per second (16,000 tiny numbers make 1 second of sound)


# =================================================================
# PART 1 - SOUND METER
# =================================================================

# A laptop microphone does not know real decibels. It only gives numbers
# between -1 and +1. We add this offset to turn them into rough decibels.
# To set it: put a phone sound-meter app next to the laptop, compare, and
# change this number until both show about the same.
MIC_OFFSET = 100

EXAMPLES = [               # (decibels, what makes this much noise)
    (30, "Whisper"),
    (60, "Normal talking"),
    (80, "Busy road traffic"),
    (90, "Pressure cooker whistle, close by"),
    (100, "Wedding DJ, 10 metres away"),
    (110, "Standing next to the DJ speaker"),
    (140, "Firecracker near the ear"),
]


def loudness_db(samples, offset=MIC_OFFSET):
    """Turn a list of sound samples into a rough decibel number.

    Step 1: square every sample, take the average, then the square root (RMS).
    Step 2: decibels = 20 x log10(RMS) + offset.
    """
    samples = np.asarray(samples, dtype=float)
    if samples.size == 0:
        return 0
    rms = np.sqrt(np.mean(samples ** 2))
    if rms < 1e-9:                       # total silence
        return 0
    return max(0, round(20 * np.log10(rms) + offset))


def safe_minutes(db):
    """How many minutes a day is this loudness safe?

    The rule used by WHO and NIOSH (USA): 85 dB is safe for 8 hours (480 minutes).
    Every 3 dB louder, the safe time becomes HALF.
    Below 85 dB we say it is safe all day (returns None).
    """
    if db < 85:
        return None
    return 480 / 2 ** ((db - 85) / 3)


def meter_colour(db):
    """Green, yellow or red, like a traffic light."""
    if db < 70:
        return "green"
    if db < 85:
        return "yellow"
    return "red"


def meter_message(db):
    """The sentence shown under the meter (English, then Hindi)."""
    minutes = safe_minutes(db)
    if minutes is None:
        if db < 70:
            return "Safe for your ears.", "कानों के लिए सुरक्षित है।"
        return "A bit loud, but OK.", "थोड़ा तेज़ है, पर ठीक है।"
    if minutes >= 60:
        hours = round(minutes / 60, 1)
        return (f"Loud! Safe for about {hours} hours a day.",
                f"तेज़ आवाज़! दिन में लगभग {hours} घंटे ही ठीक है।")
    if minutes >= 1:
        m = round(minutes)
        word = "minute" if m == 1 else "minutes"
        return (f"Danger! Safe for only {m} {word}. Move away from the speaker.",
                f"खतरा! सिर्फ़ {m} मिनट ही ठीक है। स्पीकर से दूर जाइए।")
    seconds = max(1, round(minutes * 60))
    return (f"Very dangerous! Ears can be hurt in {seconds} seconds. Move away now.",
            f"बहुत खतरनाक! {seconds} सेकंड में कान खराब हो सकते हैं। अभी दूर जाइए।")


def closest_example(db):
    """Find the everyday sound that is closest to this loudness."""
    best = EXAMPLES[0]
    for example in EXAMPLES:
        if abs(example[0] - db) < abs(best[0] - db):
            best = example
    return best[1]


def make_dj_beat(seconds=4, bpm=120):
    """Make a pretend DJ beat with maths: a deep 'boom' (a sine wave that fades)
    on every beat, plus a little hiss. Used for the demo."""
    t = np.arange(int(0.25 * RATE)) / RATE
    boom = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 12)        # 60 Hz bass drum
    beat = np.zeros(int(seconds * RATE))
    step = int(RATE * 60 / bpm)
    for start in range(0, len(beat) - len(boom), step):
        beat[start:start + len(boom)] += boom
    beat += np.random.default_rng(1).normal(0, 0.05, len(beat))   # hiss
    return np.clip(beat * 0.8, -1, 1)


# =================================================================
# PART 2 - HEARING CHECK ("digits in noise")
# =================================================================
# How it works:
#   1. The app plays 3 numbers, like "4 - 7 - 1", hidden inside a hiss.
#   2. You type what you heard.
#   3. Right?  Next time the numbers are SOFTER.   Wrong?  Next time LOUDER.
#   4. After 12 rounds we see how soft the numbers could get before you
#      stopped hearing them. That is your score.
# Good ears can hear the numbers even when they are softer than the hiss.

ROUNDS = 12          # 12 rounds of 3 numbers takes about 60 seconds
START_SNR = 0        # start with numbers as loud as the hiss (0 dB)
STEP = 2             # each round, change by 2 dB
LAST = 8             # average the last 8 rounds

# QUICK mode for judges: only 5 rounds (about 25 seconds).
# We start a little softer (-4 dB, where most good ears already are) and take
# bigger steps (3 dB), so we reach your level fast. Then we average the last 4.
MODES = {
    "quick": {"rounds": 5, "start": -4, "step": 3, "last": 4},
    "full":  {"rounds": ROUNDS, "start": START_SNR, "step": STEP, "last": LAST},
}
NOISE_LEVEL = 0.05   # loudness of the hiss (always the same)

_digit_cache = {}


def read_wav(path):
    """Read a .wav file into a list of numbers between -1 and +1."""
    with wave.open(path, "rb") as f:
        frames = f.readframes(f.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(float) / 32768


def to_wav_bytes(samples, rate=RATE):
    """Turn numbers back into a .wav file (in memory) that a browser can play.
    Works for mono (1 column) and stereo (2 columns)."""
    samples = np.asarray(samples, dtype=float)
    channels = 1 if samples.ndim == 1 else samples.shape[1]
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(channels)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())
    return buffer.getvalue()


def digit_sound(d):
    """The recorded voice saying one number (0 to 9)."""
    if d not in _digit_cache:
        _digit_cache[d] = read_wav(os.path.join(SOUNDS_FOLDER, f"{d}.wav"))
    return _digit_cache[d]


def new_digits():
    """Pick 3 random numbers, like [4, 7, 1]."""
    return [random.randint(0, 9) for _ in range(3)]


def make_round(digits, snr_db, ear="both"):
    """Build the sound for one round: 3 numbers inside a hiss.

    snr_db = how much louder the numbers are than the hiss.
      +6 means numbers are louder (easy), -10 means numbers are softer (hard).
    """
    gap = np.zeros(int(0.3 * RATE))
    speech = np.concatenate([np.concatenate([digit_sound(d), gap]) for d in digits])

    # Put half a second of hiss before and after the numbers.
    pad = int(0.5 * RATE)
    total = len(speech) + 2 * pad
    noise = np.random.normal(0, NOISE_LEVEL, total)

    # Make the numbers exactly snr_db louder (or softer) than the hiss.
    speech_rms = np.sqrt(np.mean(speech[speech != 0] ** 2))
    wanted_rms = NOISE_LEVEL * 10 ** (snr_db / 20)
    speech = speech * (wanted_rms / speech_rms)

    mix = noise.copy()
    mix[pad:pad + len(speech)] += speech

    # If it is too loud for the speaker, make everything softer together.
    peak = np.max(np.abs(mix))
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    return to_ear(mix, ear)


def to_ear(sound, ear):
    """Send the sound to both ears, or only the left or right ear (stereo)."""
    if ear == "both":
        return sound
    silent = np.zeros_like(sound)
    if ear == "left":
        return np.column_stack([sound, silent])
    return np.column_stack([silent, sound])


def check_answer(typed, digits):
    """True only if all 3 numbers are right, in the right order.
    Spaces and dashes are ignored, so '4 7 1' and '4-7-1' are both fine."""
    only_numbers = [c for c in str(typed) if c.isdigit()]
    return only_numbers == [str(d) for d in digits]


def next_snr(snr_db, was_right, step=STEP):
    """The 'staircase': right -> make it harder, wrong -> make it easier."""
    if was_right:
        snr_db -= step
    else:
        snr_db += step
    return max(-20, min(10, snr_db))      # stay between -20 and +10


def hearing_threshold(snr_history, last=LAST):
    """Average of the last 8 rounds (4 in quick mode). This is the 'speech reception threshold':
    the softness at which you get about half the rounds right.
    Lower (more minus) is better."""
    last = snr_history[-last:]
    return round(sum(last) / len(last), 1)


def kaan_score(threshold):
    """Turn the threshold into a simple score out of 100.
    -12 dB or better = 100.   +4 dB or worse = 0."""
    score = (4 - threshold) / 16 * 100
    return int(max(0, min(100, round(score))))


def result_message(threshold):
    """What the result means. This is a SCREENING, not a diagnosis.
    The cut-offs are rough. We will check them on our classmates."""
    if threshold <= -8:
        return ("green", "Your hearing check looks good. Keep your ears safe from loud DJs!",
                "आपके कान अच्छे लग रहे हैं। तेज़ DJ से कान बचाकर रखिए!")
    if threshold <= -5:
        return ("yellow", "Not clear. Please do the test again in a quiet room.",
                "पक्का नहीं कह सकते। शांत कमरे में फिर से टेस्ट कीजिए।")
    return ("red", "Please get your ears checked by an ENT doctor. The district hospital tests hearing for free.",
            "कृपया कान के डॉक्टर (ENT) से जाँच कराइए। ज़िला अस्पताल में मुफ़्त जाँच होती है।")


# =================================================================
# PART 3 - MEMORY (saved only on this laptop)
# =================================================================

def read_results():
    """Read everything we saved. If there is no file yet, start empty."""
    if not os.path.exists(DATA_FILE):
        return {"tests": [], "noise": []}
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def write_results(data):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def now():
    return datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")


def save_test(nickname, ear, threshold, score):
    """Save one hearing check. We save only a nickname, never a full name."""
    data = read_results()
    data["tests"].append({"when": now(), "who": nickname or "Guest", "ear": ear,
                          "threshold": threshold, "score": score})
    write_results(data)


def save_noise(place, db):
    """Save one noise reading for our 'Shaadi Season Noise Diary'."""
    data = read_results()
    data["noise"].append({"when": now(), "place": place or "Unknown", "db": db})
    write_results(data)
