"""SHALINI — live conversational voice (LiveKit): turn-taking, interruptions, streamed speech.

Runs entirely locally on your mic + speakers — no LiveKit server or cloud account needed:

    py shalini_live.py console

LiveKit handles the natural-conversation layer (voice-activity detection, turn detection,
barge-in / interruptions, audio streaming). SHALINI's own brain (memory + specialist
departments + task-based key routing + multilingual replies) and voice (Sarvam/Piper) are
plugged in via voice/livekit_adapters.py — so you keep everything we built.
"""

import asyncio
import logging
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

# Console mode runs the audio loop entirely LOCALLY (no server connection), but the
# LiveKit worker still validates that credentials exist. These dummy values satisfy
# that check for local use; set real LIVEKIT_* env vars only if you later want remote
# (web/phone) access. The secret is 32+ chars to avoid a weak-key warning.
if sys.argv[1:2] == ["console"]:
    os.environ.setdefault("LIVEKIT_URL", "ws://localhost:7880")
    os.environ.setdefault("LIVEKIT_API_KEY", "devkey")
    os.environ.setdefault("LIVEKIT_API_SECRET", "shalini-local-console-only-not-a-real-secret")

from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli
from livekit.plugins import silero

from brain.application import application_session
from voice.livekit_adapters import ShaliniSTT, ShaliniLLM, ShaliniTTS

logger = logging.getLogger(__name__)


async def entrypoint(ctx: JobContext):
    await ctx.connect()
    ears = ShaliniSTT()
    brain = application_session("voice")
    if hasattr(brain, "handle_async"):
        async def shutdown():
            brain.cancel_pending()

        ctx.add_shutdown_callback(shutdown)
    session = AgentSession(
        vad=await asyncio.to_thread(silero.VAD.load),
        stt=ears,
        llm=ShaliniLLM(brain, ears),
        tts=ShaliniTTS(),
        turn_handling={
            "turn_detection": "vad",
            "interruption": {"mode": "vad", "min_words": 2},
            "endpointing": {"min_delay": 0.8},
            "preemptive_generation": {"enabled": False},
        },
    )

    @session.on("conversation_item_added")
    def on_conversation_item(event):
        if getattr(event.item, "interrupted", False):
            logger.info("LiveKit interrupted an assistant response")

    instructions = ("You are SHALINI." if hasattr(brain, "handle_async")
                    else "You are SHALINI. Your real persona and brain are the orchestrator.")
    await session.start(
        agent=Agent(instructions=instructions),
        room=ctx.room,
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
