# Kaan Bachao 👂 (Save Your Ears)

**Shows how loud the wedding DJ really is, how many minutes that loudness is safe, and checks your hearing in about 25 seconds with numbers hidden in a hiss.**

🌐 **Live app:** https://kaan-bachao.vercel.app  
🐍 **Python code (my project):** [`python/`](python)  
🧩 **Website code:** [`website/`](website)

LEAD Championship 2026 · Coding Champs (Senior, Python) · Theme: *Healthy India – Digital Health*  
Made by **Mihiran Dadhich, Class 7**, Shri Veer Patta Sr. Sec. School, Amet (Rajasthan)

## Two versions, one brain

- **Python version** – my main project, in [`python/`](python). [`app.py`](python/app.py) is the *face* (screens and buttons, made with Streamlit). [`kaan_brain.py`](python/kaan_brain.py) is the *brain* (all the thinking, no buttons).
- **Website version** – the same app, so anyone can open it on a phone without installing Python. The website is plain HTML + JavaScript (`website/index.html`, `website/app.js`). It needs no server, so it also works offline once opened.

## Press a button → see the code behind it

| On the app you press / see | Python (my code) | Same thing on the website |
|---|---|---|
| 🎤 **Start listening** (Noise Meter) | [`loudness_db()`](python/kaan_brain.py#L53) | [`loudnessDb()`](website/app.js#L19) |
| **How long is it safe?** | [`safe_minutes()`](python/kaan_brain.py#L68) | [`safeMinutes()`](website/app.js#L25) |
| Green / yellow / red message | [`meter_message()`](python/kaan_brain.py#L89) | [`meterMessage()`](website/app.js#L27) |
| 🥁 **Play a DJ beat** | [`make_dj_beat()`](python/kaan_brain.py#L119) | [`makeDjBeat()`](website/app.js#L96) |
| ▶️ **Start the test** – numbers hidden in hiss | [`make_round()`](python/kaan_brain.py#L193) | [`makeRound()`](website/app.js#L70) |
| Right → harder, wrong → easier (staircase) | [`next_snr()`](python/kaan_brain.py#L240) | [`nextSnr()`](website/app.js#L41) |
| Final result + score out of 100 | [`hearing_threshold()`](python/kaan_brain.py#L249) · [`kaan_score()`](python/kaan_brain.py#L257) | [`threshold()`](website/app.js#L42) · [`resultMessage()`](website/app.js#L44) |
| 📒 **Results** / Noise Diary | [`save_test()`](python/kaan_brain.py#L299) · [`save_noise()`](python/kaan_brain.py#L307) | [`store()`](website/app.js#L15) (saved only on this phone) |

Click any blue name to jump straight to that line of code.

## The heart of the code

The safety rule in 4 lines: 85 dB is safe for 8 hours, and every 3 dB louder halves the safe time. ([see it in the file](python/kaan_brain.py#L68))

```python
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
```

## How AI is used (and where it is not)

**No AI is used.** Every result comes from simple maths rules that are written in [`kaan_brain.py`](python/kaan_brain.py): decibels from the microphone, the WHO/NIOSH rule (85 dB is safe for 8 hours, every 3 dB louder halves the time) and the WHO-style “digits in noise” hearing staircase.

## Safe and responsible

- It is a **screening game, not a medical test**. A low score only says: please get your ears checked by a doctor.
- Nothing is sent to a server. Results stay on the same laptop / phone.
- The microphone number is an estimate (each microphone is different); the app says so on screen.

## Run the Python version yourself

Needs Python 3.11 or newer. Inside the `python` folder:

```
pip install -r requirements.txt
streamlit run app.py
```

Works fully offline. No key needed. Use wired headphones for the hearing check.
 On Windows you can also double-click `1_install.bat` and then `2_start.bat`.

_The live site deploys automatically from the `website/` folder of this repo (Vercel)._
