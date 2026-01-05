$env:PYTHONPATH = "C:\Users\liamf\Proyectos\AgenteAdmin\Backend\agent-backend;" + $env:PYTHONPATH

Write-Host "🧠 Starting Agent Backend..."
Write-Host "   Port: 8080"
Write-Host "---------------------------------------------------"

# Install requirements if needed (using pip directly to be safe)
pip install -r requirements.txt

# Run Uvicorn using python module syntax
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
