import os
import sys
import uuid
import torch
import soundfile as sf
import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path

# --- CONFIG ---
HOST = "0.0.0.0"
PORT = 8000
VOICES_DIR = Path("voices")
OUTPUT_DIR = Path("/app/generated_audio")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_VOICE_PROFILE = "jarvis" # Default ID, not filename
ACTIVE_VOICE_ID = DEFAULT_VOICE_PROFILE
# --------------

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TTS_Server")

# Add src to path
base_dir = os.path.dirname(os.path.abspath(__file__))
src_path = os.path.join(base_dir, "chatterbox_repo", "src")
if src_path not in sys.path:
    sys.path.append(src_path)

try:
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS, Conditionals
except ImportError as e:
    logger.error(f"Could not import Chatterbox. Error: {e}")
    sys.exit(1)

# Initialize App
app = FastAPI(title="F5-TTS Service API")

# Global Model
tts_model = None
device = "cpu"
VOICE_CACHE = {}

class TTSRequest(BaseModel):
    text: str
    voice_id: str = None # If None, uses ACTIVE_VOICE_ID
    speed: float = 1.0
    nfe_step: int = 32

class SetVoiceRequest(BaseModel):
    voice_id: str

@app.on_event("startup")
async def load_model():
    global tts_model, device
    
    # Device Detection
    if torch.cuda.is_available():
        device = "cuda"
        logger.info(f"✅ GPU Detected: {torch.cuda.get_device_name(0)}")
    else:
        logger.warning("⚠️ using CPU. Generation will be slow.")

    logger.info("⏳ Loading TTS Model...")
    tts_model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    
    
    # Pre-load default voice profile to memory if exists
    default_profile_path = VOICES_DIR / f"{DEFAULT_VOICE_PROFILE}.pt"
    if default_profile_path.exists():
        logger.info(f"🧠 Loading Default Voice Memory: {DEFAULT_VOICE_PROFILE}")
        try:
            conds = Conditionals.load(default_profile_path).to(device)
            tts_model.conds = conds
            VOICE_CACHE["default"] = conds
            logger.info("✅ Voice Memory Loaded Successfully")
        except Exception as e:
            logger.error(f"Failed to load default voice profile: {e}")
    else:
        logger.warning(f"Default voice profile not found at {default_profile_path}")

    OUTPUT_DIR.mkdir(exist_ok=True)
    logger.info("🚀 Server Ready!")

@app.get("/tts/voice/active")
async def get_active_voice():
    return {"active_voice_id": ACTIVE_VOICE_ID}

@app.post("/tts/voice/active")
async def set_active_voice(req: SetVoiceRequest):
    global ACTIVE_VOICE_ID, tts_model
    
    # Check if exists
    voice_path = VOICES_DIR / f"{req.voice_id}.pt"
    if not voice_path.exists():
        raise HTTPException(status_code=404, detail=f"Voice '{req.voice_id}' not found")
    
    try:
        # Load and cache if not already
        if req.voice_id not in VOICE_CACHE:
            conds = Conditionals.load(voice_path).to(device)
            VOICE_CACHE[req.voice_id] = conds
        
        ACTIVE_VOICE_ID = req.voice_id
        logger.info(f"✅ Active voice switched to: {ACTIVE_VOICE_ID}")
        return {"status": "success", "active_voice_id": ACTIVE_VOICE_ID}
    except Exception as e:
        logger.error(f"Failed to set voice: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def cleanup_old_audio(keep=5):
    """Keep only the N most recent audio files to save space."""
    try:
        files = sorted(OUTPUT_DIR.glob("*.wav"), key=os.path.getmtime, reverse=True)
        if len(files) > keep:
            for f in files[keep:]:
                try:
                    os.remove(f)
                    logger.info(f"🗑️ GC: Deleted old file {f.name}")
                except Exception as e:
                    logger.warning(f"GC Error deleting {f.name}: {e}")
    except Exception as e:
        logger.warning(f"GC Cleanup failed: {e}")

@app.post("/tts/generate")
async def generate_speech(req: TTSRequest):
    global tts_model
    
    # Run Garbage Collector
    cleanup_old_audio(keep=1) # Aggressive cleanup as requested (keep only latest + 1 buffer)

    if not tts_model:
        raise HTTPException(status_code=503, detail="Model not loaded yet")

    try:
        req_id = str(uuid.uuid4())
        req_id = str(uuid.uuid4())
        logger.info(f"[{req_id}] Generating audio for: '{req.text[:30]}...'")

        # Determine target voice ID
        target_voice = req.voice_id if (req.voice_id and req.voice_id != "default") else ACTIVE_VOICE_ID
        logger.info(f"[{req_id}] Using voice: {target_voice}")

        # Determine conditionals (Voice Memory)
        current_conds = None
        
        # Check cache first
        if target_voice in VOICE_CACHE:
            current_conds = VOICE_CACHE[target_voice]
        else:
            # Try to load from disk
            voice_path = VOICES_DIR / f"{target_voice}.pt"
            if voice_path.exists():
                try:
                    loaded_conds = Conditionals.load(voice_path).to(device)
                    VOICE_CACHE[target_voice] = loaded_conds
                    current_conds = loaded_conds
                except Exception as e:
                    logger.error(f"Failed to load voice {target_voice}: {e}")
            else:
                logger.warning(f"Voice ID '{target_voice}' not found.")

        # Fallback logic simplified: if current_conds is still None, use what's in ACTIVE or default
        if current_conds is None:
             # Try fallback to whatever is active or cached as default
             if ACTIVE_VOICE_ID in VOICE_CACHE:
                 current_conds = VOICE_CACHE[ACTIVE_VOICE_ID]
             elif "default" in VOICE_CACHE:
                 current_conds = VOICE_CACHE["default"]
             elif tts_model.conds is not None:
                 current_conds = tts_model.conds
             else:
                 raise HTTPException(status_code=500, detail="No voice profile loaded.")

        # Set the conditionals for this generation
        tts_model.conds = current_conds

        # Generate Audio
        # Note: speed/nfe_step support depends on the model's generate method args.
        # Looking at mtl_tts.py, generate() takes 'text', 'audio_prompt_path'.
        # Speed/Quality controls might be internal parameters not exposed in simple generate().
        # We will ignore speed/nfe for now unless we modify generate().
        
        wav = tts_model.generate(
            req.text,
            language_id="es",
            audio_prompt_path=None # Use loaded conditionals
        )

        # Convert tensor to numpy
        if isinstance(wav, torch.Tensor):
            wav = wav.squeeze().cpu().numpy()

        # Save to file
        filename = f"{req_id}.wav"
        output_path = OUTPUT_DIR / filename
        
        sf.write(output_path, wav, tts_model.sr)
        logger.info(f"[{req_id}] Saved to {output_path}")

        return {
            "status": "success",
            "file_path": str(output_path.absolute()), # Return absolute path for backend
            "filename": filename
        }

    except Exception as e:
        logger.error(f"Generation Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
