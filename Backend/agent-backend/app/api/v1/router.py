from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import logging

# Services
from app.core.tts_client import tts_client
from app.core.llm import llm_service 

logger = logging.getLogger(__name__)

api_router = APIRouter()

import shutil
import os
from fastapi import UploadFile, File

@api_router.post("/upload-temp")
async def upload_temp_file(file: UploadFile = File(...)):
    """
    Temporarily saves a file for the agent to use.
    Returns the absolute local path.
    """
    try:
        upload_dir = "/app/uploads"
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, file.filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        logger.info(f"File uploaded to {file_path}")
        return {"file_path": file_path, "filename": file.filename}
    except Exception as e:
        logger.error(f"Error uploading file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    voice_enabled: bool = True
    voice_speed: float = 1.0
    voice_quality: int = 32 # 16=Fast, 32=High, 64=Ultra
    voice_id: str = "default"
    conversation_id: Optional[str] = None

import uuid

class ChatResponse(BaseModel):
    text: str
    conversation_id: str
    audio_url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

@api_router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Main chat endpoint.
    1. Receives user message.
    2. Calls LLM (with Rotation) + Memory.
    3. Generates Audio (if enabled).
    4. Returns text + audio link.
    """
    try:
        logger.info(f"Received chat request: {request.message[:50]}...")
        
        # Manage Conversation ID
        conv_id = request.conversation_id
        if not conv_id:
            conv_id = str(uuid.uuid4())
        
        # 1. Get Response from LLM (Stateful)
        response_text = await llm_service.get_response(
            new_user_message=request.message, 
            conversation_id=conv_id
        )
        
        # 2. Generate Audio if enabled
        audio_url = None
        if request.voice_enabled and response_text:
            # Call TTS Service
            # We explicitly pass the quality settings from the request
            audio_path = await tts_client.generate_audio(
                text=response_text, 
                voice_id=request.voice_id,
                speed=request.voice_speed,
                nfe_step=request.voice_quality
            )
            
            if audio_path:
                # audio_path is absolute: /app/generated_audio/uuid.wav
                # Extract filename and construct static URL
                import os
                filename = os.path.basename(audio_path)
                # Ensure we point to the backend's exposed port
                audio_url = f"http://localhost:8001/static/audio/{filename}"

        return ChatResponse(
            text=response_text,
            conversation_id=conv_id,
            audio_url=audio_url,
            metadata={
                "model": llm_service.rotator.get_current_model(), 
                "voice_enabled": request.voice_enabled
            }
        )

    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))
