FROM python:3.10-slim

WORKDIR /app

# Install system dependencies for audio
RUN apt-get update && apt-get install -y \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy local chatterbox repo if needed, or install deps
# Assuming we list deps manually or use a requirements file.
# Since we don't have a requirement file for this service in the list, 
# I'll create a minimal one inline or install crucial packages.

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn \
    python-multipart \
    torch \
    torchaudio \
    soundfile \
    librosa \
    numpy \
    scipy \
    transformers \
    accelerate \
    cached_path \
    wandb \
    einops \
    vector_quantize_pytorch \
    vocos \
    pydub \
    static-ffmpeg \
    diffusers \
    resemble-perth \
    conformer \
    safetensors \
    spacy-pkuseg \
    pykakasi \
    gradio \
    pyloudnorm \
    omegaconf \
    s3tokenizer

# Copy app code
COPY . .

# Install chatterbox from local repo if valid, or just rely on code
# The code imports 'chatterbox', so we need it in pythonpath
ENV PYTHONPATH="${PYTHONPATH}:/app/chatterbox_repo/src"

EXPOSE 8000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
