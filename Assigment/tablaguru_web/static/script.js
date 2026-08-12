const messagesEl = document.getElementById('messages');
const userInput = document.getElementById('userInput');
const sendBtn = document.getElementById('sendBtn');
const startBtn = document.getElementById('startBtn');
const avatarCircle = document.getElementById('avatarCircle');
const avatarStatus = document.getElementById('avatarStatus');
const voiceToggle = document.getElementById('voiceToggle');

let voiceEnabled = true;
const SPEECH_LANG_CODE = 'en-IN'; // speech is always English, regardless of reply language
let availableVoices = [];

// Preferred voice names per language — common ones available on Windows/Chrome/Edge.
// The code falls back gracefully if none of these exist on the user's system.
const PREFERRED_VOICE_NAMES = {
    'en-IN': ['Microsoft Ravi', 'Google हिन्दी', 'Ravi'],
    'hi-IN': ['Microsoft Hemant', 'Microsoft Madhur', 'Google हिन्दी'],
    'ta-IN': ['Microsoft Valluvar', 'Google தமிழ்'],
    'bn-IN': ['Microsoft Bashkar', 'Google বাংলা'],
    'ms-MY': ['Microsoft Osman', 'Google Bahasa Melayu'],
    'zh-CN': ['Microsoft Yunxi', 'Google 普通话'],
    'es-ES': ['Microsoft Alvaro', 'Google español'],
    'fr-FR': ['Microsoft Henri', 'Google français'],
};

function loadVoices() {
    availableVoices = window.speechSynthesis.getVoices();
}
loadVoices();
if ('speechSynthesis' in window) {
    window.speechSynthesis.onvoiceschanged = loadVoices;
}

function pickVoiceFor(langCode) {
    if (!availableVoices.length) loadVoices();

    const preferredNames = PREFERRED_VOICE_NAMES[langCode] || [];
    for (const name of preferredNames) {
        const match = availableVoices.find(v => v.name.includes(name));
        if (match) return match;
    }
    // fall back to any voice matching the language code
    const langMatch = availableVoices.find(v => v.lang === langCode);
    if (langMatch) return langMatch;
    // fall back to any voice matching just the language prefix (e.g. "hi" of "hi-IN")
    const prefix = langCode.split('-')[0];
    const prefixMatch = availableVoices.find(v => v.lang.startsWith(prefix));
    if (prefixMatch) return prefixMatch;
    return null; // browser default
}

voiceToggle.addEventListener('click', () => {
    voiceEnabled = !voiceEnabled;
    voiceToggle.textContent = voiceEnabled ? '🔊 Voice: On' : '🔇 Voice: Off';
    voiceToggle.classList.toggle('off', !voiceEnabled);
    if (!voiceEnabled) {
        window.speechSynthesis.cancel();
        setAvatarState('idle');
    }
});

function setAvatarState(state) {
    if (state === 'speaking') {
        avatarCircle.classList.add('speaking');
        avatarStatus.textContent = 'Speaking...';
    } else {
        avatarCircle.classList.remove('speaking');
        avatarStatus.textContent = 'Idle';
    }
}

function speak(text) {
    if (!voiceEnabled || !('speechSynthesis' in window) || !text) return;
    window.speechSynthesis.cancel();

    // Strip markdown-ish symbols so it doesn't read them aloud
    const cleanText = text
        .replace(/[*_`#|]/g, '')
        .replace(/\n{2,}/g, '. ')
        .replace(/\n/g, ' ');

    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.rate = 1;
    utterance.pitch = 1;
    utterance.lang = SPEECH_LANG_CODE;

    const voice = pickVoiceFor(SPEECH_LANG_CODE);
    if (voice) utterance.voice = voice;

    utterance.onstart = () => setAvatarState('speaking');
    utterance.onend = () => setAvatarState('idle');
    utterance.onerror = () => setAvatarState('idle');
    window.speechSynthesis.speak(utterance);
}

function addMessage(role, text, speechText) {
    const wrap = document.createElement('div');
    wrap.className = `msg ${role}`;
    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? '🧑' : '🥁';
    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.textContent = text;
    wrap.appendChild(avatar);
    wrap.appendChild(bubble);
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;

    if (role === 'assistant') {
        speak(speechText || text);
    }
    return wrap;
}

function addQuickOptions() {
    const optionsWrap = document.createElement('div');
    optionsWrap.className = 'quick-options';
    const options = [
        { label: '📜 History', cmd: 'history' },
        { label: '🥁 Taals', cmd: 'taals' },
        { label: '📝 Summary', cmd: 'summary' },
        { label: '❓ Help', cmd: 'help' },
    ];
    options.forEach(opt => {
        const btn = document.createElement('button');
        btn.textContent = opt.label;
        btn.onclick = () => sendMessage(opt.cmd);
        optionsWrap.appendChild(btn);
    });
    messagesEl.appendChild(optionsWrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function addVideo(videoId) {
    const wrap = document.createElement('div');
    wrap.className = 'video-embed';
    wrap.innerHTML = `<iframe width="360" height="203" src="https://www.youtube.com/embed/${videoId}" frameborder="0" allowfullscreen></iframe>`;
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

startBtn.addEventListener('click', async () => {
    const name = document.getElementById('name').value || 'Student';
    const title = document.getElementById('title').value;
    const skill_level = document.getElementById('skill').value;
    const goal_duration = document.getElementById('goal').value || 'no fixed goal';

    const res = await fetch('/api/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, title, skill_level, goal_duration }),
    });
    const data = await res.json();

    messagesEl.innerHTML = '';
    addMessage('assistant', data.greeting, data.speech);

    userInput.disabled = false;
    sendBtn.disabled = false;
    userInput.focus();
});

async function sendMessage(overrideText) {
    const text = overrideText || userInput.value.trim();
    if (!text) return;

    addMessage('user', text);
    userInput.value = '';
    userInput.disabled = true;
    sendBtn.disabled = true;

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text }),
        });
        const data = await res.json();

        if (data.error) {
            addMessage('assistant', `Error: ${data.error}`);
        } else if (data.type === 'greeting_options') {
            addMessage('assistant', data.reply, data.speech);
            addQuickOptions();
        } else if (data.type === 'taals') {
            addMessage('assistant', data.reply, data.speech);
            Object.values(data.videos).forEach(videoId => addVideo(videoId));
        } else if (data.type === 'video') {
            addMessage('assistant', data.reply, data.speech);
            addVideo(data.video_id);
        } else {
            addMessage('assistant', data.reply, data.speech);
        }
    } catch (err) {
        addMessage('assistant', `Connection error: ${err}`);
    }

    userInput.disabled = false;
    sendBtn.disabled = false;
    userInput.focus();
}

sendBtn.addEventListener('click', () => sendMessage());
userInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendMessage();
});
