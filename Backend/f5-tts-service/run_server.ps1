$env:PYTHONPATH = "C:\Users\liamf\Proyectos\AgenteAdmin\Backend\f5-tts-service\chatterbox_repo\src;" + $env:PYTHONPATH
$env:TTS_SERVICE_URL = "http://localhost:8000"

Write-Host "🚀 Starting TTS API Server..."
Write-Host "   Port: 8000"
Write-Host "   URL: http://localhost:8000/tts/generate"
Write-Host "---------------------------------------------------"

.\venv_chatterbox\Scripts\python.exe server.py
