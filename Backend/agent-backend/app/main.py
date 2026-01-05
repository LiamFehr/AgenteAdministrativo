from fastapi import FastAPI
from dotenv import load_dotenv

load_dotenv() # Load env vars before imports

from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logger import logger

app = FastAPI(
    title="AgenteAdmin API",
    description="Backend for the AI Admin Agent (TaskFlow Integration)",
    version="1.0.0"
)

# Configure CORS
origins = [
    "http://localhost:3000", # React default
    "http://localhost:5173", # Vite default
    "http://localhost:8080", # TaskFlow Main Backend
    "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount TTS generated audio directory as static to serve files
audio_dir = "/app/generated_audio"
if not os.path.exists(audio_dir):
    os.makedirs(audio_dir, exist_ok=True)

app.mount("/static/audio", StaticFiles(directory=audio_dir), name="audio")

# Include API Router
app.include_router(api_router, prefix="/api/v1")

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "Agent Backend"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=True)
