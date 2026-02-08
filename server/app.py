import uuid
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from bot import run_bot

app = FastAPI()

# ---------------- CORS ----------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_headers=["*"],
    allow_methods=["*"],
)

# ---------------- In-memory agent registry ----------------
AGENTS = {
    "agent_1": {
        "name": "Default Assistant",
        "personality": "Helpful",
        "temperature": 0.4,
    }
}

# ---------------- REST ----------------
@app.get("/agents")
async def get_agents():
    return {
        "agents": AGENTS,
        "total_agents": len(AGENTS),
    }


@app.post("/connect/{agent_id}")
async def connect(agent_id: str):
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Agent not found")

    conversation_id = str(uuid.uuid4())

    return {
        "conversation_id": conversation_id,
        "ws_url": f"ws://localhost:7860/ws/{conversation_id}",
    }


# ---------------- WebSocket ----------------
@app.websocket("/ws/{conversation_id}")
async def ws_endpoint(websocket: WebSocket, conversation_id: str):
    await websocket.accept()
    logger.info(f"[WS] connected conversation={conversation_id}")

    try:
        await run_bot(
            websocket=websocket,
            conversation_id=conversation_id,
            agent_id="agent_1",
        )
    except Exception as e:
        logger.error(f"[WS] error: {e}", exc_info=True)
    finally:
        await websocket.close()
        logger.info(f"[WS] closed conversation={conversation_id}")
