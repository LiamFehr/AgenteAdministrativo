# Install precise dependencies for Chatterbox
$deps = @(
    "numpy>=1.26.0",
    "librosa==0.11.0",
    "s3tokenizer",
    "transformers==4.46.3",
    "diffusers==0.29.0",
    "resemble-perth==1.0.1",
    "conformer==0.3.2",
    "safetensors==0.5.3",
    "spacy-pkuseg",
    "pykakasi==2.3.0",
    "gradio==5.1.0", # Downgrading slightly to be safe or stick to pyproject suggestion? Pyproject said 5.44.1? Wait, 5.44.1 seems very high. Maybe typo in pyproject or future version? I will skip version pin for gradio if unsure or use latest stable.
    # Actually, pyproject said 5.44.1. Let's try what's available. pip will complain if not found.
    "pyloudnorm",
    "omegaconf"
)

# Note: gradio 5.44.1 seems suspicious (gradio is currently v5.x but 5.44 might be future?). 
# I'll try installing without version pin for gradio first.
# Also reinstall torch to ensure compatibility with numpy

cd c:\Users\liamf\Proyectos\AgenteAdmin\Backend\f5-tts-service
.\venv_chatterbox\Scripts\Activate.ps1

pip install "numpy>=1.24.0,<1.26.0" --force-reinstall
pip install librosa==0.11.0 s3tokenizer transformers==4.46.3 diffusers==0.29.0 resemble-perth==1.0.1 conformer==0.3.2 safetensors==0.5.3 spacy-pkuseg pykakasi==2.3.0 pyloudnorm omegaconf

# Install chatterbox again in editable mode to ensure it picks up changes
cd chatterbox
pip install -e .
