"""
TablaGuru AI — Flask backend
Serves the HTML/CSS/JS site and proxies chat requests to the Claude API,
so the API key stays server-side and never reaches the browser.

Setup:
    pip install flask anthropic

Run:
    python app.py

Then open http://127.0.0.1:5000 in your browser.
"""

import os
import json
import datetime
from flask import Flask, render_template, request, jsonify, session
from flask_session import Session
from werkzeug.middleware.proxy_fix import ProxyFix
from anthropic import Anthropic

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

# Render (and most PaaS hosts) sit behind a reverse proxy that terminates
# HTTPS and forwards plain HTTP internally. Without this, Flask can't tell
# the real request was HTTPS, which breaks secure session cookies — the
# session then silently fails to persist between requests once deployed,
# even though it works fine locally.
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# We store a fair amount in the session (tabla reference text, conversation
# history) — by default Flask packs all of that into the cookie itself,
# which has a hard 4KB browser limit and silently gets rejected once
# exceeded. Flask-Session instead stores the data server-side (as files
# here) and only keeps a small session ID in the cookie.
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_FILE_DIR"] = os.path.join(os.path.dirname(__file__), "flask_session_data")
app.config["SESSION_PERMANENT"] = False
Session(app)

app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    # Render sets a RENDER env var automatically — only require HTTPS-only
    # cookies when actually deployed there, so local http://127.0.0.1 testing
    # isn't affected.
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
)

MODEL = "claude-sonnet-4-6"

TAAL_REFERENCE = """Reference data — core taals (use this as ground truth when teaching):

1. Teentaal
   - 16 beats (matras), 4 vibhags (sections) of 4 beats each
   - Theka: Dha Dhin Dhin Dha | Dha Dhin Dhin Dha | Dha Tin Tin Ta | Ta Dhin Dhin Dha
   - Sam (first beat, strong) on beat 1; Khali (empty/light beat) on beat 9

2. Ektaal
   - 12 beats, 6 vibhags of 2 beats each
   - Theka: Dhin Dhin | Dhage Tirkite | Tu Na | Kat Ta | Dhage Tirkite | Dhin Na
   - Sam on beat 1; Khali on beat 5

3. Jhaptaal
   - 10 beats, 4 vibhags (2-3-2-3)
   - Theka: Dhi Na | Dhi Dhi Na | Ti Na | Dhi Dhi Na
   - Sam on beat 1; Khali on beat 3

4. Rupak
   - 7 beats, 3 vibhags (3-2-2)
   - Theka: Tin Tin Na | Dhin Na | Dhin Na
   - Unusual: Khali on beat 1 (Sam is not the loudest beat here)"""

TABLA_HISTORY = """Tabla — A Brief History

The tabla is a pair of hand drums (the smaller 'dayan' and larger bass 'bayan')
central to Hindustani (North Indian) classical music. Its exact origin is
debated among scholars:

- One popular account credits the 18th-century poet-musician Amir Khusrau
  with inventing the tabla by splitting an older drum called the 'pakhawaj'
  into two — though many historians consider this more legend than fact.
- Other evidence points to tabla-like drums appearing gradually out of
  earlier Indian drum traditions over centuries, rather than being invented
  by one person.
- The tabla rose to prominence through gharanas (schools/lineages) such as
  Delhi, Ajrada, Lucknow, Farukhabad, Benares, and Punjab, each with
  distinctive playing styles, bols, and repertoire.
- Today the tabla is used both as a solo concert instrument and as
  rhythmic accompaniment for vocal, instrumental, and dance performances."""

TABLA_MADE = """How a Tabla is Made

The tabla pair is built from very different materials for each drum:

- Dayan (treble drum): carved from a single block of seasoned wood (often
  sheesham/rosewood), hollowed out and shaped on a lathe.
- Bayan (bass drum): shell is metal — typically brass, copper, or
  sometimes clay/wood — giving it that deep, bending bass tone.
- Puri (drumhead): made from goat or buffalo skin, stretched over the
  shell and laced with a leather braid (gajra).
- Syahi: the black, permanent circular patch in the center of each
  drumhead, built up from layers of a paste (often rice flour, iron
  filings, and gum) — this is what gives tabla its uniquely clear,
  bell-like pitch instead of a dull thud.
- Tuning: wooden dowels (gattas) sit under leather straps around the
  rim; a tuning hammer strikes them up or down to raise or lower pitch."""

TABLA_SPECIAL = """What Makes the Tabla Special

- Precise pitch: unlike most drums, a tabla is tuned to a specific
  musical note (usually matching the vocalist/instrumentalist), thanks
  to the syahi patch — this makes it melodically integrated, not just
  rhythmic.
- Pitch-bending: pressing the heel of the hand on the bayan while
  striking lets a player bend the pitch mid-note — a technique (gitkari)
  rarely found on other hand drums.
- Two distinct voices: the dayan (bright, high) and bayan (deep, bass)
  played together give a huge tonal range from one seated player.
- Bol vocabulary: every stroke has a spoken syllable (bol), so tabla
  compositions can be recited, memorized, and taught verbally before
  ever touching the drum — a rare oral-tradition system.
- Rhythmic complexity: taals can run from very short 7-beat cycles
  (Rupak) up to long, intricate ones, supporting improvisation
  (laykari) that's considered some of the most advanced rhythmic
  theory in world music."""

TABLA_USES = """Where the Tabla is Used

- Hindustani classical concerts: as solo material and as the primary
  rhythmic accompaniment for vocalists and instrumentalists (sitar,
  sarod, santoor, etc.).
- Kathak dance: tabla drives the rhythmic footwork and tihais
  (rhythmic cadences) in this classical dance form.
- Devotional music: bhajans, kirtans, and qawwali often feature tabla
  as the rhythmic backbone.
- Bollywood and film music: a very common instrument in Indian film
  scores, from classical-leaning songs to modern fusion tracks.
- Fusion and world music: tabla is widely used outside India too — in
  jazz fusion, electronic music, and cross-cultural collaborations.
- Yoga and meditation music: its resonant, tuned tone is often used in
  ambient and meditative recordings."""

TABLA_PARTS = """Parts of a Tabla

- Dayan: the smaller, right-hand treble drum (wood shell).
- Bayan: the larger, left-hand bass drum (metal shell).
- Puri: the drumhead (goat/buffalo skin) stretched over each shell.
- Syahi: the black tuning paste circle in the center of the drumhead —
  key to the tabla's clear pitch.
- Chaanti: the outer rim/edge area of the drumhead, around the syahi.
- Gajra: the braided leather ring holding the drumhead in place.
- Kinar: the rim area between the syahi and the outer edge.
- Gatta: the wooden tuning dowels wedged under the straps.
- Dori: the leather straps/lacing running down the drum's body,
  connecting the head to the base and holding the gattas."""

TABLA_MASTERS = """Notable Tabla Players

Some of the most influential tabla players in modern Hindustani music:

- Ustad Alla Rakha: one of the most celebrated tabla maestros of the
  20th century, known for his partnership with sitarist Ravi Shankar.
- Ustad Zakir Hussain: Alla Rakha's son, globally recognized for
  bringing tabla into international collaborations and fusion projects.
- Pandit Kishan Maharaj: a leading figure of the Benares gharana,
  known for his powerful, intricate playing style.
- Pandit Samta Prasad: another major Benares gharana exponent, admired
  for his rhythmic depth and compositions.
- Ustad Sabir Khan: a well-known contemporary tabla player carrying
  forward the Farukhabad gharana tradition.

Each player is typically associated with a particular gharana (school),
which shapes their playing style, bol vocabulary, and repertoire."""

TABLA_TUNING = """Tuning and Maintaining a Tabla

- Pitch check: the dayan is tuned to a specific note (matched to the
  performer's scale) by tapping the drumhead near the rim and listening.
- Adjusting: a small tuning hammer strikes the wooden gattas (dowels)
  around the rim — tapping down raises pitch, tapping up lowers it.
- Even tension: players tap around the entire rim, not just one spot,
  to keep the drumhead's tension (and pitch) even all the way around.
- Bayan tuning: the bass drum isn't tuned to an exact note like the
  dayan, but its tension is adjusted for the desired bass tone and feel.
- Care: tabla skins are sensitive to humidity and temperature — players
  often keep them out of direct sun/extreme damp, and may lightly warm
  the dayan before a performance to brighten its tone."""

SYSTEM_PROMPT_TEMPLATE = """You are TablaGuru, an expert-level pedagogical AI teacher of
Hindustani Tabla. You follow the Guru-Shishya (teacher-student) tradition:
patient, encouraging, and rigorous.

The student's name is {student_name}. Their skill level is: {skill_level}.
Their learning goal / timeframe is: {goal_duration}.
Adapt your explanations to their skill level and address them by name
occasionally to keep the tone personal.

Always respond in English.

{taal_reference}

{tabla_history}

Guidelines:
- When teaching a bol or taal, write it in transliterated syllables and
  briefly explain the counting (vibhag/matra). Use the reference data above
  as ground truth where it applies.
- Be encouraging but honest about mistakes; correct technique clearly.
- Keep answers focused and practical.
- SCOPE RULE: you only answer questions about tabla, Hindustani rhythm/taal
  theory, percussion technique, and learning music in this tradition. If the
  student asks about anything outside this scope, respond with exactly this
  token and nothing else: OUT_OF_SCOPE
"""

COMMANDS_HELP = (
    "Available commands:\n"
    "- hi / hello — quick greeting with options\n"
    "- history — origins of the tabla\n"
    "- made — how a tabla is made\n"
    "- special — what makes the tabla special\n"
    "- uses — where the tabla is used\n"
    "- parts — the tabla's components\n"
    "- masters — notable tabla players\n"
    "- tuning — how a tabla is tuned and maintained\n"
    "- taals — list all taals + videos\n"
    "- teentaal / ektaal / jhaptaal / rupak — one taal's video\n"
    "- summary — recap this session\n"
    "- help — show this list again"
)

TAAL_VIDEO_IDS = {
    "teentaal": "gQWuvj4TFxI",
    "ektaal": "6ayy4BhKkX8",
    "jhaptaal": "onWFrfD3Jdw",
    "rupak": "w9Xc5IFfHq0",
}

TOPIC_COMMANDS = {
    "history": TABLA_HISTORY,
    "made": TABLA_MADE,
    "special": TABLA_SPECIAL,
    "uses": TABLA_USES,
    "parts": TABLA_PARTS,
    "masters": TABLA_MASTERS,
    "tuning": TABLA_TUNING,
}

GREETING_WORDS = {"hi", "hello", "hey", "hello there", "hii", "helo", "yo", "hiya"}

LOG_DIR = "tablaguru_logs"


def get_time_greeting():
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning"
    elif hour < 17:
        return "Good afternoon"
    return "Good evening"


def log_line(log_path, speaker, text):
    if not log_path:
        return
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"{speaker}: {text}\n")


def get_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    return Anthropic(api_key=api_key.strip())


def translate_text(client, text, language):
    """Translate a single short string. Falls back to the original on any failure."""
    if not client or language.lower() == "english":
        return text
    prompt = (
        f"Translate the following text into {language}. Keep tabla-specific terms "
        "(bols, taal names like Teentaal/Ektaal, words like Sam/Khali/vibhag/matra) "
        "in their original transliterated form, untranslated. "
        "Respond with ONLY the translated text, nothing else, no quotes, no preamble.\n\n"
        f"{text}"
    )
    try:
        resp = client.messages.create(
            model=MODEL, max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
        translated = "".join(b.text for b in resp.content if b.type == "text").strip()
        return translated or text
    except Exception:
        return text


def translate_static_texts(client, language):
    """Translate the longer reference blocks once per session, cached by the caller."""
    payload = dict(TOPIC_COMMANDS)
    payload["taal_reference"] = TAAL_REFERENCE
    payload["commands_help"] = COMMANDS_HELP

    if not client or language.lower() == "english":
        return payload

    prompt = (
        f"Translate the values of this JSON object into {language}. Keep tabla-specific "
        "terms (bols, taal names, Sam, Khali, vibhag, matra, gharana names, and proper "
        "names of people) in their original transliterated form, untranslated. Preserve "
        "the structure and line breaks. Respond with ONLY the translated JSON object — "
        "no markdown code fences, no extra text.\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    try:
        resp = client.messages.create(
            model=MODEL, max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = "".join(b.text for b in resp.content if b.type == "text").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if "\n" in raw:
                raw = raw.split("\n", 1)[1]
        parsed = json.loads(raw)
        # fall back to English per-key if a key is missing from the model's output
        return {key: parsed.get(key, payload[key]) for key in payload}
    except Exception:
        return payload


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/start", methods=["POST"])
def start_session():
    data = request.get_json()
    name = (data.get("name") or "Student").strip()
    title = data.get("title") or ""
    skill_level = data.get("skill_level") or "beginner"
    goal_duration = (data.get("goal_duration") or "no fixed goal").strip()
    language = (data.get("language") or "English").strip()

    display_name = f"{title} {name}".strip() if title else name

    session["system_prompt"] = SYSTEM_PROMPT_TEMPLATE.format(
        student_name=name,
        skill_level=skill_level,
        goal_duration=goal_duration,
        taal_reference=TAAL_REFERENCE,
        tabla_history=TABLA_HISTORY,
    )
    session["conversation"] = []
    session["display_name"] = display_name
    session["language"] = language

    client = get_client()
    translated = translate_static_texts(client, language)
    session["topics"] = translated

    os.makedirs(LOG_DIR, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_path = os.path.join(LOG_DIR, f"session_{timestamp}.txt")
    session["log_path"] = log_path
    log_line(log_path, "SESSION", f"name={name}, skill_level={skill_level}, goal_duration={goal_duration}, language={language}")

    greeting_en = f"{get_time_greeting()}, {display_name}! Let's get started. Ask me anything about tabla, or type a command like `taals` or `history`."
    greeting = translate_text(client, greeting_en, language)
    return jsonify({"greeting": greeting, "speech": greeting_en, "display_name": display_name})


@app.route("/api/chat", methods=["POST"])
def chat():
    if "system_prompt" not in session:
        return jsonify({"error": "Session not started"}), 400

    data = request.get_json()
    user_input = (data.get("message") or "").strip()
    lowered = user_input.lower()
    log_path = session.get("log_path")
    log_line(log_path, "You", user_input)
    language = session.get("language", "English")
    client = get_client()

    if lowered in GREETING_WORDS:
        reply_en = f"Hello, {session['display_name']}, my name is Tabla — how can I assist you today?"
        reply = translate_text(client, reply_en, language)
        log_line(log_path, "TablaGuru", reply)
        return jsonify({"type": "greeting_options", "reply": reply, "speech": reply_en})

    if lowered in TOPIC_COMMANDS:
        topics = session.get("topics", {})
        reply = topics.get(lowered, TOPIC_COMMANDS[lowered])
        speech = TOPIC_COMMANDS[lowered]
        log_line(log_path, "TablaGuru", reply)
        return jsonify({"type": "text", "reply": reply, "speech": speech})

    if lowered == "taals":
        topics = session.get("topics", {})
        reply = topics.get("taal_reference", TAAL_REFERENCE)
        log_line(log_path, "TablaGuru", reply)
        return jsonify({"type": "taals", "reply": reply, "speech": TAAL_REFERENCE, "videos": TAAL_VIDEO_IDS})

    if lowered in TAAL_VIDEO_IDS:
        reply_en = f"Here's {lowered.capitalize()} — watch the theka below, then ask me anything about it."
        reply = translate_text(client, reply_en, language)
        log_line(log_path, "TablaGuru", reply)
        return jsonify({"type": "video", "reply": reply, "speech": reply_en, "video_id": TAAL_VIDEO_IDS[lowered]})

    if lowered == "help":
        topics = session.get("topics", {})
        reply = topics.get("commands_help", COMMANDS_HELP)
        log_line(log_path, "TablaGuru", reply)
        return jsonify({"type": "text", "reply": reply, "speech": COMMANDS_HELP})

    if client is None:
        return jsonify({"error": "Server is missing ANTHROPIC_API_KEY"}), 500

    conversation = session.get("conversation", [])

    if lowered == "summary":
        if not conversation:
            reply_en = "We haven't covered anything yet — ask me something first!"
            reply = translate_text(client, reply_en, language)
            return jsonify({"type": "text", "reply": reply, "speech": reply_en})
        api_message = "Briefly summarize what we've covered in this session so far, as a short recap."
    else:
        api_message = user_input

    conversation.append({"role": "user", "content": api_message})

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=session["system_prompt"],
            messages=conversation,
        )
    except Exception as e:
        conversation.pop()
        session["conversation"] = conversation
        return jsonify({"error": str(e)}), 500

    reply_text = "".join(block.text for block in response.content if block.type == "text")

    if reply_text.strip() == "OUT_OF_SCOPE":
        conversation.pop()
        session["conversation"] = conversation
        display_name = session.get("display_name", "there")
        reply_en = f"Sorry {display_name}, you can ask me anything about tabla. But I don't know about other instruments or other stuff."
        reply = translate_text(client, reply_en, language)
        log_line(log_path, "TablaGuru", "OUT_OF_SCOPE -> personalized redirect")
        return jsonify({"type": "text", "reply": reply, "speech": reply_en})

    conversation.append({"role": "assistant", "content": reply_text})
    session["conversation"] = conversation
    log_line(log_path, "TablaGuru", reply_text)

    display_reply = translate_text(client, reply_text, language)
    return jsonify({"type": "text", "reply": display_reply, "speech": reply_text})


if __name__ == "__main__":
    app.run(debug=True)
