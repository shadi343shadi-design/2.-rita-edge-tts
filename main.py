import os
import hmac
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
import edge_tts

app = FastAPI(title="RITA Edge TTS", version="1.0.0")

class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    voice: str = Field(default="ar-SY-AmanyNeural", min_length=3, max_length=100)
    rate: str = Field(default="+0%", pattern=r"^[+-]?(?:[0-9]|[1-9][0-9])%$")
    pitch: str = Field(default="+0Hz", pattern=r"^[+-]?(?:[0-9]|[1-9][0-9])Hz$")

def check_key(provided: str | None):
    expected = os.getenv("TTS_API_KEY", "")
    if not expected:
        raise HTTPException(status_code=503, detail="TTS_API_KEY is not configured")
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")

@app.get("/")
async def home():
    return {"service": "RITA Edge TTS", "status": "online"}

@app.get("/health")
async def health():
    return {"ok": True, "api_key_configured": bool(os.getenv("TTS_API_KEY"))}

@app.post("/tts")
async def synthesize(body: SpeechRequest, x_api_key: str | None = Header(default=None)):
    check_key(x_api_key)
    try:
        communicate = edge_tts.Communicate(
            text=body.text,
            voice=body.voice,
            rate=body.rate,
            pitch=body.pitch,
        )
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])
        if not audio:
            raise HTTPException(status_code=502, detail="No audio returned by speech provider")
        return Response(
            content=bytes(audio),
            media_type="audio/mpeg",
            headers={"Content-Disposition": 'attachment; filename="rita.mp3"'},
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS provider error: {type(exc).__name__}")
