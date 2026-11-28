"""
KAAN BACHAO - THE FACE (frontend)

This file draws the screens and buttons. It does not do the thinking:
for that it calls the functions in kaan_brain.py.

To start the app, type this in the terminal:
    streamlit run app.py
"""

import os
import time

import streamlit as st

import kaan_brain as brain

st.set_page_config(page_title="Kaan Bachao", page_icon="👂", layout="wide")

COLOURS = {"green": "#16a34a", "yellow": "#eab308", "red": "#dc2626"}


# ---------------------------------------------------------------
# SPEAKER AND MICROPHONE
# sounddevice talks to the laptop's speaker and microphone.
# If it does not work, the app uses the browser instead (slower but OK).
# ---------------------------------------------------------------
@st.cache_resource
def get_sounddevice():
    try:
        import sounddevice as sd
        sd.query_devices()
        return sd
    except Exception:
        return None


sd = get_sounddevice()


def play(sound):
    """Play a sound on the laptop (headphones)."""
    if sd:
        sd.play(sound, brain.RATE)
    else:
        st.audio(brain.to_wav_bytes(sound), format="audio/wav", autoplay=True)


def run_in_browser(html):
    """Run a small JavaScript program in the browser (used to put the cursor in the box)."""
    if hasattr(st, "iframe"):          # new Streamlit versions
        st.iframe(html, height=1)
    else:                              # older Streamlit versions
        import streamlit.components.v1 as components
        components.html(html, height=0)


def focus_answer_box():
    run_in_browser("""<script>
      setTimeout(() => {
        const box = window.parent.document.querySelector('input[type="text"]');
        if (box) { box.focus(); }
      }, 300);
    </script>""")


def big_meter(placeholder, db):
    """Draw the big coloured number and the bar."""
    colour = COLOURS[brain.meter_colour(db)]
    width = min(100, max(2, (db - 30) / 90 * 100))      # 30 dB = empty, 120 dB = full
    english, hindi = brain.meter_message(db)
    placeholder.markdown(f"""
      <div style="text-align:center;padding:10px;border-radius:16px;border:3px solid {colour}">
        <div style="font-size:84px;font-weight:800;color:{colour};line-height:1">{db} dB</div>
        <div style="background:#e5e7eb;border-radius:10px;height:34px;margin:12px 0">
          <div style="width:{width}%;background:{colour};height:34px;border-radius:10px"></div>
        </div>
        <div style="font-size:22px;font-weight:600">{english}</div>
        <div style="font-size:20px">{hindi}</div>
        <div style="color:#6b7280">About as loud as: {brain.closest_example(db)}</div>
      </div>""", unsafe_allow_html=True)


# ---------------------------------------------------------------
# REMEMBER THINGS BETWEEN CLICKS
# ---------------------------------------------------------------
for name, start in [("test", None), ("loudest", None), ("offset", brain.MIC_OFFSET)]:
    if name not in st.session_state:
        st.session_state[name] = start

# ---------------------------------------------------------------
# LEFT SIDE: the menu
# ---------------------------------------------------------------
st.sidebar.title("👂 Kaan Bachao")
st.sidebar.caption("Save Your Ears · कान बचाओ")
page = st.sidebar.radio("Go to", ["🔊 Noise Meter", "👂 Hearing Check", "📒 Our Results", "📖 Our Story"])
st.sidebar.divider()
if sd:
    st.sidebar.success("Speaker and mic: ready")
else:
    st.sidebar.warning("Using the browser for sound (sounddevice not found)")
st.sidebar.info("This is a screening, not a diagnosis. The laptop mic is not a certified meter, so numbers are approximate.")
st.sidebar.markdown("A project by **Mihiran Dadhich**  \nClass 7 · Shri Veer Patta Sr Sec School, Amet")


# ===============================================================
# SCREEN 1: NOISE METER
# ===============================================================
if page == "🔊 Noise Meter":
    st.title("🔊 How loud is it?")
    st.write("Hold the laptop where you stand. The meter listens and turns **green, yellow or red**.")

    left, right = st.columns([3, 2])
    with left:
        placeholder = st.empty()
        big_meter(placeholder, 40)
        place = st.text_input("Where are you? (for our Noise Diary)", placeholder="e.g. Shaadi DJ near our house")

        b1, b2 = st.columns(2)
        listen = b1.button("🎤 Listen for 10 seconds", type="primary", use_container_width=True)
        beat = b2.button("🥁 Play a DJ beat and measure", use_container_width=True)

        if sd and (listen or beat):
            chunk = int(0.2 * brain.RATE)                     # 0.2 seconds at a time
            loudest = 0
            if listen:
                for _ in range(50):                           # 50 x 0.2 s = 10 seconds
                    sound = sd.rec(chunk, samplerate=brain.RATE, channels=1)
                    sd.wait()
                    db = brain.loudness_db(sound, st.session_state.offset)
                    loudest = max(loudest, db)
                    big_meter(placeholder, db)
            else:
                recorded = sd.playrec(brain.make_dj_beat(), samplerate=brain.RATE, channels=1)
                sd.wait()
                for start in range(0, len(recorded), chunk):  # show it again, 0.2 s at a time
                    db = brain.loudness_db(recorded[start:start + chunk], st.session_state.offset)
                    loudest = max(loudest, db)
                    big_meter(placeholder, db)
                    time.sleep(0.2)
            st.session_state.loudest = loudest

        if not sd:
            clip = st.audio_input("Record 5 seconds of sound")
            if clip:
                import io, wave, numpy as np
                with wave.open(io.BytesIO(clip.getvalue())) as f:
                    sound = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16) / 32768
                st.session_state.loudest = brain.loudness_db(sound, st.session_state.offset)

        if st.session_state.loudest:
            db = st.session_state.loudest
            st.subheader(f"Loudest: {db} dB")
            big_meter(placeholder, db)
            if st.button("💾 Save in Noise Diary"):
                brain.save_noise(place, db)
                st.success("Saved!")

    with right:
        st.subheader("How long is it safe?")
        st.write("Rule from WHO and NIOSH: **85 dB is safe for 8 hours. Every 3 dB more, the safe time halves.**")
        rows = []
        for db, what in brain.EXAMPLES:
            minutes = brain.safe_minutes(db)
            if minutes is None:
                safe = "All day"
            elif minutes >= 60:
                safe = f"{round(minutes / 60, 1)} hours"
            elif minutes >= 1:
                safe = f"{round(minutes)} min"
            else:
                safe = f"{max(1, round(minutes * 60))} seconds"
            rows.append({"Sound": what, "dB": db, "Safe for": safe})
        st.table(rows)
        with st.expander("⚙️ Match the mic to a real sound meter"):
            st.write("Keep a phone sound-meter app next to the laptop. Change this number until both show the same.")
            st.session_state.offset = st.number_input("Mic offset (dB)", 60, 140, st.session_state.offset)


# ===============================================================
# SCREEN 2: HEARING CHECK (digits in noise)
# ===============================================================
elif page == "👂 Hearing Check":
    st.title("👂 Hearing check: 25 or 60 seconds")
    test = st.session_state.test

    if test is None:                                   # --- before the test ---
        st.markdown("""
1. Put on **wired headphones**. Sit in a quiet place.
2. Set the laptop volume to **50%**, the same for everyone.
3. You will hear **3 numbers** inside a hiss. Type them and press **Enter**.
4. Right answer: the numbers get softer. Wrong: they get louder. **Guess if you are not sure.**
""")
        c1, c2 = st.columns(2)
        nickname = c1.text_input("Your nickname (not your full name)")
        ear = c2.radio("Which ear?", ["both", "left", "right"], horizontal=True)
        mode = st.radio("How long?", ["quick", "full"], horizontal=True,
                        format_func=lambda m: "⚡ Quick: 5 rounds, about 25 s (for judges)" if m == "quick"
                        else "Full: 12 rounds, about 60 s (most exact)")
        a, b = st.columns(2)
        if a.button("🔈 Volume check (easy numbers 1 2 3)", use_container_width=True):
            play(brain.make_round([1, 2, 3], 10, ear))
        if b.button("▶️ Start the test", type="primary", use_container_width=True):
            m = brain.MODES[mode]
            st.session_state.test = {"who": nickname, "ear": ear, "snr": m["start"], "mode": mode, **m,
                                     "digits": brain.new_digits(), "history": [], "right": [],
                                     "done": False}
            st.session_state.play_now = True
            st.rerun()

    elif not test["done"]:                             # --- during the test ---
        number = len(test["history"]) + 1
        st.progress(number / test["rounds"], text=f"Round {number} of {test['rounds']}")
        if st.session_state.get("play_now"):
            play(brain.make_round(test["digits"], test["snr"], test["ear"]))
            st.session_state.play_now = False
        with st.form("answer", clear_on_submit=True):
            typed = st.text_input("Type the 3 numbers you heard", max_chars=5)
            sent = st.form_submit_button("Check ✔", type="primary")
        focus_answer_box()
        if sent:
            right = brain.check_answer(typed, test["digits"])
            test["history"].append(test["snr"])
            test["right"].append(right)
            test["snr"] = brain.next_snr(test["snr"], right, test["step"])
            if len(test["history"]) == test["rounds"]:
                test["done"] = True
                test["threshold"] = brain.hearing_threshold(test["history"], test["last"])
                test["score"] = brain.kaan_score(test["threshold"])
                brain.save_test(test["who"], test["ear"], test["threshold"], test["score"])
            else:
                test["digits"] = brain.new_digits()
                st.session_state.play_now = True
            st.rerun()
        if st.button("Stop the test"):
            st.session_state.test = None
            st.rerun()

    else:                                              # --- the result ---
        colour, english, hindi = brain.result_message(test["threshold"])
        c = COLOURS[colour]
        st.markdown(f"""
          <div style="text-align:center;padding:16px;border-radius:16px;border:4px solid {c}">
            <div style="font-size:26px">Kaan Score</div>
            <div style="font-size:96px;font-weight:800;color:{c};line-height:1">{test['score']}</div>
            <div style="font-size:18px;color:#6b7280">Threshold: {test['threshold']} dB · {sum(test['right'])} of {test['rounds']} right · ear: {test['ear']} · {test['mode']} test</div>
            <div style="font-size:24px;font-weight:600;margin-top:10px">{english}</div>
            <div style="font-size:22px">{hindi}</div>
          </div>""", unsafe_allow_html=True)
        st.subheader("Your staircase")
        st.caption("Each dot is one round. Down = the numbers got softer (you were right). Up = louder (you missed).")
        st.line_chart({"Numbers vs hiss (dB)": test["history"]})
        if test["mode"] == "quick":
            st.info("This was the 25-second quick check. For a more exact result, do the Full test (12 rounds) in a quiet room.")
        st.warning("This is a screening, not a diagnosis. Only an ENT doctor and a hearing test machine (audiometer) can say for sure.")
        if st.button("🔁 Next person", type="primary"):
            st.session_state.test = None
            st.rerun()


# ===============================================================
# SCREEN 3: OUR RESULTS
# ===============================================================
elif page == "📒 Our Results":
    st.title("📒 Our Results")
    data = brain.read_results()
    st.subheader("Hearing checks")
    if data["tests"]:
        st.dataframe(data["tests"], use_container_width=True)
        scores = [t["score"] for t in data["tests"]]
        st.metric("People tested", len(scores), help="Saved only on this laptop")
        st.metric("Average Kaan Score", round(sum(scores) / len(scores)))
        st.metric("Asked to see a doctor", sum(1 for t in data["tests"] if brain.result_message(t["threshold"])[0] == "red"))
    else:
        st.info("No tests yet.")
    st.subheader("Shaadi Season Noise Diary")
    if data["noise"]:
        st.bar_chart({n["place"] + " · " + n["when"]: n["db"] for n in data["noise"]})
        st.dataframe(data["noise"], use_container_width=True)
    else:
        st.info("No noise readings saved yet.")


# ===============================================================
# SCREEN 4: OUR STORY
# ===============================================================
else:
    story = os.path.join(os.path.dirname(os.path.abspath(__file__)), "our_story.md")
    with open(story, encoding="utf-8") as f:
        st.markdown(f.read())
