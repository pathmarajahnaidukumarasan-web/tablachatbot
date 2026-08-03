"""
TablaGuru AI — Streamlit Web App
A web-based pedagogical chatbot for Hindustani Tabla instruction,
following the Guru-Shishya teaching tradition. Same Claude-powered
logic as the CLI version, wrapped in a browser chat UI.

Setup:
    pip install streamlit anthropic

Run:
    streamlit run tablaguru_streamlit.py

The app will open in your browser automatically (usually http://localhost:8501).
"""

import os
import datetime
import streamlit as st
from anthropic import Anthropic

# ---- Configuration --------------------------------------------------------

MODEL = "claude-sonnet-4-6"

TAAL_REFERENCE = """
Reference data — core taals (use this as ground truth when teaching):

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
   - Unusual: Khali on beat 1 (Sam is not the loudest beat here)
"""

TABLA_HISTORY = """
Tabla — A Brief History

The tabla is a pair of hand drums (the smaller 'dayan' and larger bass 'bayan')
central to Hindustani (North Indian) classical music. Its exact origin is
debated among scholars:

- One popular account credits the 18th-century poet-musician Amir Khusrau
  with inventing the tabla by splitting an older drum called the 'pakhawaj'
  into two — though many historians consider this more legend than fact.
- Other evidence points to tabla-like drums appearing gradually out of
  earlier Indian drum traditions (including the pakhawaj and the folk
  'naqqara') over centuries, rather than being invented by one person.
- The tabla rose to prominence through gharanas (schools/lineages) such as
  Delhi, Ajrada, Lucknow, Farukhabad, Benares, and Punjab, each with
  distinctive playing styles, bols, and repertoire.
- Today the tabla is used both as a solo concert instrument and as
  rhythmic accompaniment for vocal, instrumental, and dance performances.
"""

SYSTEM_PROMPT_TEMPLATE = """You are TablaGuru, an expert-level pedagogical AI teacher of
Hindustani Tabla. You follow the Guru-Shishya (teacher-student) tradition:
patient, encouraging, and rigorous. You teach bols (syllables), taals
(rhythmic cycles), theka patterns, playing technique, and the history of
the instrument.

The student's name is {student_name}. Their skill level is: {skill_level}.
Their learning goal / timeframe is: {goal_duration}.
Adapt your explanations to their skill level, and keep their stated goal
timeframe in mind when pacing suggestions. Address them by name
occasionally to keep the Guru-Shishya tone personal.

{taal_reference}

{tabla_history}

Guidelines:
- When teaching a bol or taal, write it out in transliterated syllables
  (e.g., Dha Dhin Dhin Dha) and briefly explain the counting (vibhag/matra).
  Use the reference data above as ground truth where it applies.
- Be encouraging but honest about mistakes; correct technique clearly.
- Keep answers focused and practical.
- If asked about the instrument's origins, draw on the history section above.
- SCOPE RULE: you only answer questions about tabla, Hindustani rhythm/taal
  theory, percussion technique, and learning music in this tradition. If the
  student asks about anything outside this scope, respond with exactly this
  token and nothing else: OUT_OF_SCOPE
"""

COMMANDS_HELP = """**Available commands:**
- `hi` / `hello` — get a quick greeting with clickable options
- `history` — learn about the origins of the tabla
- `taals` — list all taals + video demonstrations
- `teentaal` / `ektaal` / `jhaptaal` / `rupak` — watch just that taal's video
- `summary` — recap what's been covered this session
- `help` — show this list again
"""

LOG_DIR = "tablaguru_logs"


def get_time_greeting():
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning"
    elif hour < 17:
        return "Good afternoon"
    return "Good evening"


def start_log_file():
    os.makedirs(LOG_DIR, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return os.path.join(LOG_DIR, f"session_{timestamp}.txt")


def log_line(log_path, speaker, text):
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"{speaker}: {text}\n")


# ---- Streamlit app ---------------------------------------------------------

st.set_page_config(page_title="TablaGuru AI", page_icon="🥁", layout="centered")

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:wght@600;700&family=Inter:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: radial-gradient(circle at 20% 0%, #241b30 0%, #14101c 55%, #0d0a13 100%);
}

h1, h2, h3 {
    font-family: 'Fraunces', serif !important;
    color: #EADFC8 !important;
}

[data-testid="stChatMessage"] {
    background-color: #1e1728;
    border: 1px solid #3a2c4d;
    border-radius: 16px;
    padding: 6px 10px;
}

[data-testid="stChatInput"] textarea {
    background-color: #1e1728 !important;
    color: #EADFC8 !important;
    border: 1px solid #C97D3F !important;
    border-radius: 12px !important;
}

.stButton button {
    background-color: #2a2038;
    color: #EADFC8;
    border: 1px solid #C97D3F;
    border-radius: 10px;
}
.stButton button:hover {
    border-color: #D9A44A;
    color: #D9A44A;
}

section[data-testid="stSidebar"] {
    background-color: #17111f;
    border-right: 1px solid #3a2c4d;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

TABLA_ICON_SVG = """
<svg width="46" height="46" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
<circle cx="16" cy="24" r="14" fill="none" stroke="#C97D3F" stroke-width="2.5"/>
<circle cx="16" cy="24" r="8" fill="none" stroke="#D9A44A" stroke-width="1.5"/>
<circle cx="34" cy="24" r="10" fill="none" stroke="#C97D3F" stroke-width="2.5"/>
<circle cx="34" cy="24" r="5" fill="none" stroke="#D9A44A" stroke-width="1.5"/>
</svg>
"""

ASSISTANT_AVATAR = "🥁"
USER_AVATAR = "🧑"

TAAL_VIDEOS = {
    "Teentaal": "https://www.youtube.com/watch?v=gQWuvj4TFxI",
    "Ektaal": "https://www.youtube.com/watch?v=6ayy4BhKkX8",
    "Jhaptaal": "https://www.youtube.com/watch?v=onWFrfD3Jdw",
    "Rupak": "https://www.youtube.com/watch?v=w9Xc5IFfHq0",
}

# --- Session state init ---
if "profile_set" not in st.session_state:
    st.session_state.profile_set = False
if "messages" not in st.session_state:
    st.session_state.messages = []  # what gets shown + sent to Claude
if "log_path" not in st.session_state:
    st.session_state.log_path = None

header_html = (
    '<div style="display:flex; align-items:center; gap:12px; margin-bottom:8px;">'
    + TABLA_ICON_SVG
    + '<div>'
    + '<div style="font-family:\'Fraunces\',serif; font-size:28px; color:#EADFC8; font-weight:700; line-height:1.1;">TablaGuru AI</div>'
    + '<div style="font-family:\'Inter\',sans-serif; font-size:13px; color:#9c8bb0;">Your Hindustani Tabla learning companion</div>'
    + '</div>'
    + '</div>'
)
st.markdown(header_html, unsafe_allow_html=True)

# --- Sidebar: profile + API key setup ---
with st.sidebar:
    st.header("Session Setup")

    api_key_input = st.text_input(
        "Anthropic API Key",
        type="password",
        value=os.environ.get("ANTHROPIC_API_KEY", ""),
        help="Your key from console.anthropic.com — kept only in this session.",
    )

    name = st.text_input("Your name", value="Student")
    title = st.selectbox("How should I address you?", ["No title", "Mr.", "Ms."])
    skill_level = st.selectbox("Skill level", ["beginner", "intermediate", "advanced"])
    goal_duration = st.text_input("Learning goal / timeframe", value="no fixed goal")

    if st.button("Start / Restart Session", type="primary"):
        display_title = "" if title == "No title" else title
        display_name = f"{display_title} {name}".strip() if display_title else name

        st.session_state.system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            student_name=name,
            skill_level=skill_level,
            goal_duration=goal_duration,
            taal_reference=TAAL_REFERENCE,
            tabla_history=TABLA_HISTORY,
        )
        st.session_state.messages = []
        st.session_state.profile_set = True
        st.session_state.display_name = display_name
        st.session_state.log_path = start_log_file()
        log_line(st.session_state.log_path, "SESSION", f"name={name}")
        log_line(st.session_state.log_path, "SESSION", f"skill_level={skill_level}")
        log_line(st.session_state.log_path, "SESSION", f"goal_duration={goal_duration}")
        st.rerun()

    st.divider()
    st.markdown(COMMANDS_HELP)

# --- Main chat area ---
if not st.session_state.profile_set:
    st.info("👈 Fill in your details in the sidebar and click **Start / Restart Session** to begin.")
    st.stop()

if not api_key_input:
    st.warning("Please enter your Anthropic API key in the sidebar to chat.")
    st.stop()

client = Anthropic(api_key=api_key_input.strip())

# Greet once at the top of a fresh session
if len(st.session_state.messages) == 0:
    greeting = get_time_greeting()
    st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(
        f"{greeting}, **{st.session_state.display_name}**! Let's get started. "
        f"Ask me anything about tabla, or type a command like `taals` or `history`."
    )

# Render existing chat history
for msg in st.session_state.messages:
    if msg["role"] in ("user", "assistant"):
        st.chat_message(msg["role"], avatar=ASSISTANT_AVATAR if msg["role"] == "assistant" else USER_AVATAR).markdown(msg["content"])

# --- Chat input ---
if "pending_command" not in st.session_state:
    st.session_state.pending_command = None

typed_input = st.chat_input("Ask TablaGuru something...")

# A clicked quick-option button counts as if the user typed that command
if st.session_state.pending_command:
    user_input = st.session_state.pending_command
    st.session_state.pending_command = None
else:
    user_input = typed_input

GREETING_WORDS = {"hi", "hello", "hey", "hello there", "hii", "helo", "yo", "hiya"}

if user_input:
    st.chat_message("user", avatar=USER_AVATAR).markdown(user_input)
    log_line(st.session_state.log_path, "You", user_input)
    lowered = user_input.strip().lower()

    if lowered in GREETING_WORDS:
        greet_reply = (
            f"Hello, **{st.session_state.display_name}**, my name is Tabla — "
            f"how can I assist you today?"
        )
        st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(greet_reply)
        log_line(st.session_state.log_path, "TablaGuru", greet_reply)

        st.markdown("**Quick options:**")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            if st.button("📜 History"):
                st.session_state.pending_command = "history"
                st.rerun()
        with col2:
            if st.button("🥁 Taals"):
                st.session_state.pending_command = "taals"
                st.rerun()
        with col3:
            if st.button("📝 Summary"):
                st.session_state.pending_command = "summary"
                st.rerun()
        with col4:
            if st.button("❓ Help"):
                st.session_state.pending_command = "help"
                st.rerun()

    elif lowered == "history":
        st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(TABLA_HISTORY)
        log_line(st.session_state.log_path, "TablaGuru", TABLA_HISTORY.strip())

    elif lowered == "taals":
        st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(TAAL_REFERENCE)
        log_line(st.session_state.log_path, "TablaGuru", TAAL_REFERENCE.strip())
        for taal_name, video_url in TAAL_VIDEOS.items():
            st.markdown(f"**{taal_name} — video demonstration:**")
            st.video(video_url)

    elif lowered in {name.lower() for name in TAAL_VIDEOS}:
        matched_name = next(n for n in TAAL_VIDEOS if n.lower() == lowered)
        st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(
            f"Here's **{matched_name}** — watch the theka being played below, "
            f"then ask me anything about counting it, its bols, or variations."
        )
        log_line(st.session_state.log_path, "TablaGuru", f"showed {matched_name} video")
        st.video(TAAL_VIDEOS[matched_name])

    elif lowered == "help":
        st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(COMMANDS_HELP)
        log_line(st.session_state.log_path, "TablaGuru", COMMANDS_HELP.strip())

    else:
        if lowered == "summary":
            api_message = "Briefly summarize what we've covered in this session so far, as a short recap."
        else:
            api_message = user_input

        st.session_state.messages.append({"role": "user", "content": user_input})
        conversation_for_api = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages
        ]
        # Swap the last entry's content if it's a summary request
        if lowered == "summary":
            conversation_for_api[-1]["content"] = api_message

        try:
            with st.spinner("TablaGuru is thinking..."):
                response = client.messages.create(
                    model=MODEL,
                    max_tokens=1024,
                    system=st.session_state.system_prompt,
                    messages=conversation_for_api,
                )
            reply_text = "".join(
                block.text for block in response.content if block.type == "text"
            )

            if reply_text.strip() == "OUT_OF_SCOPE":
                reply_text = (
                    "That's not in my database — I can only help with tabla-related "
                    f"topics. Try one of these instead:\n\n{COMMANDS_HELP}"
                )
                st.session_state.messages.pop()  # don't keep off-topic Q in context
            else:
                st.session_state.messages.append({"role": "assistant", "content": reply_text})

            st.chat_message("assistant", avatar=ASSISTANT_AVATAR).markdown(reply_text)
            log_line(st.session_state.log_path, "TablaGuru", reply_text)

        except Exception as e:
            st.error(f"Error contacting Claude API: {e}")
            if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
                st.session_state.messages.pop()
