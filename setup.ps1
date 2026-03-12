Write-Host "=========================================="
Write-Host "Initiating Windows Environment Setup..."
Write-Host "=========================================="

# Step 1: Create the virtual environment
Write-Host "`n[1/4] Creating Python virtual environment (venv)..."
python -m venv venv

# Step 2: Activate the environment
Write-Host "[2/4] Activating the environment..."
.\venv\Scripts\Activate.ps1

# Step 3: Upgrade pip to circumvent installation errors
Write-Host "[3/4] Upgrading pip..."
python -m pip install --upgrade pip

# Step 4: Install the required packages
Write-Host "[4/4] Installing Python dependencies..."
# Assuming you have a requirements.txt file, or we can install playwright directly
pip install playwright
playwright install

Write-Host "`n=========================================="
Write-Host "SUCCESS: Windows Setup Complete!"
Write-Host "To activate this environment manually in the future, run: .\venv\Scripts\Activate.ps1"
Write-Host "=========================================="
