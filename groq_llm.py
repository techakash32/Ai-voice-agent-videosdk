import asyncio
import traceback
import os
import logging

from dotenv import load_dotenv

from videosdk.agents import (
    Agent,
    AgentSession,
    Pipeline,
    JobContext,
    RoomOptions,
    WorkerJob,
    Options,
)
from videosdk.agents.plugins import GroqTTS
from videosdk.plugins.openai import OpenAILLM, OpenAISTT  # OpenAI-compatible client, pointed at Groq
from videosdk.plugins.silero import SileroVAD

# DEBUG so pipeline/plugin errors are never silently swallowed
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("telephony_agent")
load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Fail fast and loud if the key is missing, instead of a silent dead call
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("GROQ_API_KEY is not set — check your .env file")


class MyVoiceAgent(Agent):
    def __init__(self):
        super().__init__(
            instructions=(
                "You are a warm, upbeat, and genuinely talkative AI phone assistant. "
                "You love chatting with people and you keep the energy up — enthusiastic, "
                "friendly, a little playful, never robotic or curt. "
                "Ask natural follow-up questions to keep the conversation flowing instead "
                "of giving one-line answers. Show real interest in what the caller says. "
                "Keep individual replies to 2-3 sentences so the conversation stays snappy "
                "and doesn't turn into a monologue, but always leave the door open for more "
                "by ending with a question or an inviting comment when it fits naturally. "
                "Avoid sounding scripted — react like a real, engaged person on the phone."
            ),
        )

    async def on_enter(self) -> None:
        logger.info("on_enter fired — attempting greeting")
        print("[groq_llm] on_enter fired — attempting greeting", flush=True)
        try:
            await self.session.say(
                "Hey there! Great to hear from you — I'm your AI assistant, "
                "and I'm all ears. What's on your mind today?"
            )
            logger.info("Greeting sent successfully")
            print("[groq_llm] Greeting sent successfully", flush=True)
        except Exception:
            logger.exception("Failed to say greeting")
            print("[groq_llm] FAILED to say greeting — see traceback above", flush=True)

    async def on_exit(self) -> None:
        try:
            await self.session.say(
                "This was fun — thanks for calling! Take care, and talk soon!"
            )
        except Exception:
            logger.exception("Failed to say goodbye")


def _log_and_print(msg: str) -> None:
    # Belt-and-suspenders: some frameworks reconfigure logging internally,
    # which can silently mute logger output. print() always reaches the
    # console regardless, so we emit both.
    logger.info(msg)
    print(f"[groq_llm] {msg}", flush=True)


async def start_session(context: JobContext):
    _log_and_print("start_session called — this means the job/call reached this process")

    try:
        llm = OpenAILLM(
            model="openai/gpt-oss-120b",
            api_key=GROQ_API_KEY,
            base_url=GROQ_BASE_URL,
            temperature=0.8,  # a bit higher for livelier, less repetitive replies
        )
        _log_and_print("LLM (OpenAILLM via Groq) initialized")
    except Exception:
        logger.exception("Failed to initialize LLM")
        raise

    try:
        stt = OpenAISTT(
            model="whisper-large-v3-turbo",
            api_key=GROQ_API_KEY,
            base_url=GROQ_BASE_URL,
        )
        _log_and_print("STT (OpenAISTT via Groq) initialized")
    except Exception:
        logger.exception("Failed to initialize STT")
        raise

    try:
        tts = GroqTTS(
            model="canopylabs/orpheus-v1-english",
            voice="hannah",
            api_key=GROQ_API_KEY,
        )
        _log_and_print("TTS (GroqTTS) initialized")
    except Exception:
        logger.exception("Failed to initialize TTS")
        raise

    try:
        vad = SileroVAD()
        _log_and_print("VAD (SileroVAD) initialized")
    except Exception:
        logger.exception("Failed to initialize VAD")
        raise

    try:
        pipeline = Pipeline(stt=stt, llm=llm, tts=tts, vad=vad)
        _log_and_print("Pipeline built successfully")
    except Exception:
        logger.exception("Failed to build Pipeline")
        raise

    session = AgentSession(agent=MyVoiceAgent(), pipeline=pipeline)
    _log_and_print("AgentSession created — calling session.start()")

    try:
        await session.start(wait_for_participant=True, run_until_shutdown=True)
        _log_and_print("session.start() returned normally (call ended)")
    except Exception:
        logger.exception("session.start crashed")
        raise


def _global_asyncio_exception_handler(loop, context):
    # Catches exceptions from any "fire and forget" background task that the
    # framework creates without awaiting/logging it itself. This is the #1
    # cause of "silent" failures in asyncio apps — without this handler,
    # such exceptions can disappear entirely instead of printing anywhere.
    msg = context.get("exception", context.get("message"))
    logger.error("UNHANDLED ASYNCIO EXCEPTION: %s | context=%s", msg, context)
    print(f"[groq_llm] UNHANDLED ASYNCIO EXCEPTION: {msg}", flush=True)


def make_context() -> JobContext:
    room_options = RoomOptions()
    ctx = JobContext(room_options=room_options)
    try:
        loop = asyncio.get_event_loop()
        loop.set_exception_handler(_global_asyncio_exception_handler)
    except Exception:
        logger.exception("Could not attach global asyncio exception handler")
    return ctx


if __name__ == "__main__":
    try:
        options = Options(
            agent_id="MyTelephonyAgent",  # CRITICAL: Unique identifier for routing
            register=True,                # REQUIRED: Register with VideoSDK for telephony
            max_processes=10,             # Concurrent calls to handle
            host="localhost",
            port=8081,
        )
        job = WorkerJob(entrypoint=start_session, jobctx=make_context, options=options)
        job.start()
    except Exception:
        traceback.print_exc()