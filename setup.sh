#!/usr/bin/env bash

echo "=========================================="
echo "Initiating Linux/macOS Environment Setup..."
echo "=========================================="

# Step 1: Create the virtual environment
echo -e "\n[1/4] Creating Python virtual environment (venv)..."
python3 -m venv venv

# Step 2: Activate the environment
echo "[2/4] Activating the environment..."
source venv/bin/activate

# Step 3: Upgrade pip to circumvent installation errors
echo "[3/4] Upgrading pip..."
pip install --upgrade pip

# Step 4: Install the required packages
echo "[4/4] Installing Python dependencies..."
pip install playwright
playwright install

echo -e "\n=========================================="
echo "SUCCESS: Linux/macOS Setup Complete!"
echo "To activate this environment manually in the future, run: source venv/bin/activate"
echo "=========================================="
