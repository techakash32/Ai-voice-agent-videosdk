# 🎙️ AI Voice Agent — VideoSDK + Gemini Live / Groq

Real-time, low-latency conversational AI voice agent built on **VideoSDK's Agents framework**, using **WebRTC** for media transport. It supports two interchangeable pipelines:

- **Gemini Live API** — a single realtime multimodal model handling STT + LLM + TTS in one pass (`main.py`)
- **Groq-powered cascading pipeline** — Whisper (STT) → GPT-OSS-120B (LLM) → Orpheus (TTS) via Groq, with Silero VAD for turn detection (`groq_llm.py`)

Both entrypoints are configured to run as **VideoSDK Telephony agents**, so the voice agent can answer real phone calls, not just meeting rooms.

---

## ✨ Features

- 🔊 Real-time, two-way voice conversation over WebRTC
- ☎️ Telephony-ready — register the agent to handle inbound/outbound calls
- 🧠 Two swappable pipelines:
  - **Realtime**: Google Gemini Live (`gemini-3.1-flash-live-preview`) — audio in, audio out, single model
  - **Cascading**: Groq Whisper (`whisper-large-v3-turbo`) STT → Groq `openai/gpt-oss-120b` LLM → Groq Orpheus TTS
- 🎚️ Voice Activity Detection via Silero VAD (Groq pipeline)
- 🗣️ Configurable agent persona/instructions and greeting/farewell messages
- 🪵 Verbose logging + global asyncio exception handler so pipeline failures are never silently swallowed
- ⚙️ Concurrent call handling via `max_processes`

---

## 🏗️ Architecture

```
Caller / Participant
        │  (WebRTC audio)
        ▼
 VideoSDK Room / Telephony Gateway
        │
        ▼
   WorkerJob → JobContext → AgentSession
        │
        ▼
   ┌─────────────────────────────┐
   │           Pipeline           │
   │                              │
   │  main.py:                    │
   │   Gemini Realtime (STT+LLM+TTS in one)
   │                              │
   │  groq_llm.py:                │
   │   Silero VAD → Groq Whisper STT
   │   → Groq GPT-OSS-120B LLM
   │   → Groq Orpheus TTS         │
   └─────────────────────────────┘
        │
        ▼
   MyVoiceAgent (persona, on_enter / on_exit hooks)
```

---

## 📁 Project Structure

```
Ai-voice-agent-videosdk/
├── main.py              # Entrypoint using Gemini Live realtime pipeline
├── groq_llm.py           # Entrypoint using Groq STT + LLM + TTS cascading pipeline
├── requirements.txt      # Python dependencies
├── pyproject.toml        # Project metadata / dependency spec
├── .python-version       # Pinned Python version
└── .gitignore
```

---

## ✅ Prerequisites

- Python **3.11+** (see `.python-version` for the exact pinned version)
- A [VideoSDK](https://app.videosdk.live) account and auth token
- API keys for whichever pipeline you plan to run:
  - **Gemini pipeline (`main.py`)**: a Google API key with access to the Gemini Live API
  - **Groq pipeline (`groq_llm.py`)**: a Groq API key

---

## 🚀 Getting Started

### 1. Clone the repo

```bash
git clone https://github.com/techakash32/Ai-voice-agent-videosdk.git
cd Ai-voice-agent-videosdk
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
# Required for VideoSDK room/telephony auth
VIDEOSDK_AUTH_TOKEN=your_videosdk_token_here

# Required for main.py (Gemini Live pipeline)
GOOGLE_API_KEY=your_google_api_key_here

# Required for groq_llm.py (Groq cascading pipeline)
GROQ_API_KEY=your_groq_api_key_here
```

> Get a VideoSDK token from your [VideoSDK dashboard](https://app.videosdk.live), and a Google API key from [Google AI Studio](https://aistudio.google.com/) or a Groq key from the [Groq console](https://console.groq.com/).

### 5. Run the agent

**Option A — Gemini Live realtime pipeline:**

```bash
python main.py
```

**Option B — Groq cascading pipeline (STT/LLM/TTS + VAD):**

```bash
python groq_llm.py
```

Either script starts a `WorkerJob` and registers the agent (`agent_id="MyTelephonyAgent"`) for telephony routing on `localhost:8081`, ready to accept up to 10 concurrent calls.

---

## ☎️ Connecting to a Phone Number (Telephony)

1. Deploy/register your agent with VideoSDK (the `register=True` option in `Options(...)` handles this on startup).
2. In your VideoSDK dashboard, go to **Telephony → Routing Rules**.
3. Create a routing rule pointing to your agent's deployment ID, using a **Dynamic** room type to support multiple simultaneous calls.
4. Call the connected number — the agent will answer with its configured greeting.

---

## 🧩 Customization

- **Change the agent's personality**: edit the `instructions` string passed to `Agent.__init__` in `MyVoiceAgent` (in either `main.py` or `groq_llm.py`).
- **Change the greeting / farewell**: edit `on_enter()` / `on_exit()` in `MyVoiceAgent`.
- **Swap models/voices**:
  - Gemini pipeline: change `model=` or `voice=` in `GeminiRealtime` / `GeminiLiveConfig` (`main.py`).
  - Groq pipeline: swap the `model=` values for `OpenAILLM`, `OpenAISTT`, or the `voice=` for `GroqTTS` (`groq_llm.py`).
- **Add tools/functions**: extend `MyVoiceAgent` using VideoSDK's `function_tool` support to give the agent custom capabilities (e.g. lookups, scheduling, CRM actions).
- **Scale concurrency**: adjust `max_processes` in `Options(...)` to change how many simultaneous calls the worker can handle.

---

## 🛠️ Tech Stack

| Layer | Tool |
|---|---|
| Real-time transport | VideoSDK (WebRTC) |
| Agent framework | `videosdk-agents` |
| Realtime model | Google Gemini Live API |
| STT (cascading) | Groq Whisper (`whisper-large-v3-turbo`) |
| LLM (cascading) | Groq `openai/gpt-oss-120b` |
| TTS (cascading) | Groq Orpheus (`canopylabs/orpheus-v1-english`) |
| VAD | Silero VAD |
| Auth | PyJWT, VideoSDK auth tokens |
| Config | `python-dotenv` |

---

## 🐞 Troubleshooting

- **Agent joins but says nothing** → check logs for `on_enter` errors; verify TTS API keys and `session.say()` isn't throwing (see the try/except logging in `groq_llm.py`).
- **`GROQ_API_KEY is not set` error** → confirm `.env` is in the project root and loaded before `groq_llm.py` runs.
- **No audio from caller** → verify VAD/STT initialization succeeded in the logs, and that mic/telephony audio routing is configured correctly in the VideoSDK dashboard.
- **Silent failures / nothing in logs** → both scripts attach a global asyncio exception handler and `traceback.print_exc()` on startup failure — check the console output closely, not just log files.

---

## 📄 License

No license file is currently included in this repository. Add one (e.g. MIT) if you intend for others to reuse this code.

---

## 🙋 Author

Built by [**Akash**](https://github.com/techakash32) — Data Science / AI-ML enthusiast.

Contributions, issues, and feature requests are welcome — feel free to open an issue or PR.
