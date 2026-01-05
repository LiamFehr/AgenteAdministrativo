# Install Chatterbox from Source

$repoUrl = "https://github.com/resemble-ai/chatterbox.git"
$serviceDir = "c:\Users\liamf\Proyectos\AgenteAdmin\Backend\f5-tts-service"

cd $serviceDir

Write-Host "Cloning Chatterbox repo..."
git clone $repoUrl

if (Test-Path "chatterbox") {
    cd chatterbox
    Write-Host "Installing dependencies..."
    ..\venv_chatterbox\Scripts\Activate.ps1
    # Check for requirements
    if (Test-Path "requirements.txt") {
        pip install -r requirements.txt
    }
    # Install package in editable mode if setup.py exists
    if (Test-Path "setup.py") {
        pip install -e .
    }
    else {
        Write-Host "No setup.py found. Checking if it's a pure cloning usage..."
    }
    
    Write-Host "Installation complete."
}
else {
    Write-Host "Clone failed."
}
