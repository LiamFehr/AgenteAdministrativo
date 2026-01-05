import logging
import os
import json
import urllib.request
import asyncio

# Configure logging
logger = logging.getLogger(__name__)

# TTS Service Configuration
TTS_SERVICE_URL = os.getenv("TTS_SERVICE_URL", "http://localhost:8000")

class TTSClient:
    def __init__(self, base_url: str = TTS_SERVICE_URL):
        self.base_url = base_url
        self.timeout = 120.0  # Seconds

    def _sync_request(self, url: str, payload: dict) -> str:
        """Synchronous urllib request to be run in a thread."""
        try:
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(
                url, 
                data=data, 
                headers={'Content-Type': 'application/json'}
            )
            
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                status_code = response.getcode()
                body = response.read().decode('utf-8')
                
                if status_code == 200:
                    data = json.loads(body)
                    file_path = data.get("file_path")
                    logger.info(f"Audio generated successfully at: {file_path}")
                    return file_path
                else:
                    logger.error(f"TTS Service failed: {status_code} - {body}")
                    return None

        except urllib.error.HTTPError as e:
            logger.error(f"HTTP Error in TTS Service: {e.code} - {e.read().decode('utf-8')}")
            return None
        except urllib.error.URLError as e:
            logger.error(f"Connection error to TTS Service: {e.reason}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in TTS Client: {e}")
            return None

    async def generate_audio(self, text: str, voice_id: str = None, speed: float = 1.0, nfe_step: int = 16) -> str:
        """
        Sends a request to the TTS service to generate audio from text.
        Uses asyncio.to_thread to run the blocking urllib call without blocking the event loop.
        """
        url = f"{self.base_url}/tts/generate"
        payload = {
            "text": text,
            "voice_id": voice_id,
            "speed": speed,
            "nfe_step": nfe_step
        }

        logger.info(f"Sending TTS request to {url} with payload: {json.dumps(payload)}")
        
        # Offload blocking I/O to a thread
        return await asyncio.to_thread(self._sync_request, url, payload)

# Singleton instance
tts_client = TTSClient()
