#!/bin/bash
# =============================================================
#  OrchestraFlow AI - Starting Up
#  Multi-Agent Project Planning & Coordination Platform
#  Was made by Oleh Datsyk
# =============================================================
cd "$(dirname "$0")"

echo "========================================================"
echo " OrchestraFlow AI - Starting Up"
echo " Multi-Agent Project Planning & Coordination Platform"
echo " Was made by Oleh Datsyk"
echo "========================================================"
echo ""

# ---- 1. Verify project files ----
if [ ! -f "app.py" ]; then
    echo "[ERROR] app.py was not found in this folder."
    echo "Make sure this script is inside the OrchestraFlow AI project folder."
    read -p "Press Enter to exit..."
    exit 1
fi
if [ ! -f "requirements.txt" ]; then
    echo "[ERROR] requirements.txt was not found in this folder."
    read -p "Press Enter to exit..."
    exit 1
fi

# ---- 2. Detect python3 ----
if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERROR] python3 was not found on this system."
    echo "Install Python 3.11+ from https://www.python.org/downloads/ or via Homebrew: brew install python@3.11"
    read -p "Press Enter to exit..."
    exit 1
fi

PY_VERSION=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)
echo "Detected Python $PY_VERSION"

if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 11 ]; }; then
    echo "[WARNING] Python 3.11+ is recommended. Found $PY_VERSION."
    echo "Continuing anyway - if installation fails, please upgrade Python."
fi

# ---- 3. Create / repair virtual environment ----
if [ ! -f ".venv/bin/python" ]; then
    echo ""
    echo "Creating virtual environment..."
    rm -rf ".venv"
    python3 -m venv .venv
    if [ $? -ne 0 ]; then
        echo "[ERROR] Failed to create the virtual environment."
        read -p "Press Enter to exit..."
        exit 1
    fi
fi

source ".venv/bin/activate"

# ---- 4. Upgrade pip and install dependencies ----
echo ""
echo "Upgrading pip..."
python -m pip install --upgrade pip >/dev/null

echo "Installing dependencies from requirements.txt (this can take a few minutes on first run)..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "[ERROR] Dependency installation failed. See the messages above."
    read -p "Press Enter to exit..."
    exit 1
fi

# ---- 5. Create .env from .env.example if missing ----
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    cp ".env.example" ".env"
    echo ""
    echo "Created a new .env file from .env.example."
fi

echo ""
echo "==========================================================="
echo " AI PROVIDER SETUP (optional but recommended)"
echo "==========================================================="
echo "OrchestraFlow AI works without any AI keys - all project"
echo "management features (projects, tasks, milestones, risks,"
echo "reports) function normally."
echo ""
echo "To unlock the multi-agent AI workflow, open the .env file"
echo "in this folder with any text editor and add one or more of:"
echo "   OPENAI_API_KEY=sk-..."
echo "   ANTHROPIC_API_KEY=sk-ant-..."
echo "   GEMINI_API_KEY=AIza..."
echo "Then restart this script."
echo "==========================================================="
echo ""

# ---- 6. Launch the server in the background ----
echo "Starting the OrchestraFlow AI server..."
uvicorn app:app --host 127.0.0.1 --port 8000 --reload &
SERVER_PID=$!

# ---- 7. Poll the health endpoint, then open the browser ----
echo "Waiting for the server to become ready..."
READY=0
for i in $(seq 1 30); do
    if curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/health 2>/dev/null | grep -q "200"; then
        READY=1
        break
    fi
    sleep 1
done

if [ "$READY" -eq 1 ]; then
    echo "Server is ready. Opening OrchestraFlow AI in your browser..."
    open "http://localhost:8000" 2>/dev/null || echo "Please open http://localhost:8000 manually."
else
    echo "[WARNING] The server did not respond within 30 seconds."
    echo "Check the log output above for errors, then open http://localhost:8000 manually once ready."
fi

echo ""
echo "OrchestraFlow AI is running (PID $SERVER_PID)."
echo "Press Ctrl+C in this window to stop the server."
wait $SERVER_PID
