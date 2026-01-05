import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    PROJECT_NAME: str = "AgenteAdmin"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Cors
    BACKEND_CORS_ORIGINS: list = ["*"]

    # LLM
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    
    # Integrations
    TTS_SERVICE_URL: str = os.getenv("TTS_SERVICE_URL", "http://localhost:8000")
    TASKFLOW_API_URL: str = os.getenv("TASKFLOW_API_URL", "http://localhost:8080/api")

settings = Settings()
