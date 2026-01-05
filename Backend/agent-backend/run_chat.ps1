Write-Host "💬 Starting Voice Chat Client..."
Write-Host "   Connecting to: http://localhost:8001"
Write-Host "---------------------------------------------------"

# Ensure requests is installed
try {
    python -c "import requests" 2>$null
    if ($LASTEXITCODE -ne 0) {
        pip install requests soundfile
    }
}
catch {
    pip install requests soundfile
}

python talk_to_agent.py
