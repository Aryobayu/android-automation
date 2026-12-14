#!/usr/bin/env bash
set -euo pipefail

SERIAL="192.168.1.3:43197"
AGENT_DIR="/data/local/tmp/ai-agent"

echo "[1/5] Creating device directories..."
adb -s "$SERIAL" shell "mkdir -p $AGENT_DIR/{logs,config,state}"

echo "[2/5] Pushing config..."
adb -s "$SERIAL" push config/device.yaml "$AGENT_DIR/config/"
adb -s "$SERIAL" push config/thresholds.yaml "$AGENT_DIR/config/"

echo "[3/5] Checking Termux installation..."
if ! adb -s "$SERIAL" shell "pm list packages" | grep -q "com.termux"; then
    echo "ERROR: Termux not installed. Install from F-Droid first:"
    echo "  https://f-droid.org/packages/com.termux/"
    exit 1
fi

echo "[4/5] Installing Termux packages (run in Termux app)..."
cat << 'TERMUX_CMDS'
# Run these inside Termux app:
pkg update && pkg install -y python nodejs git openssh termux-api
pip install --upgrade pip
pip install websockets pydantic pyyaml httpx playwright lxml cssselect readability-lxml beautifulsoup4 aiofiles psutil
playwright install chromium
TERMUX_CMDS

echo "[5/5] Pushing agent source..."
adb -s "$SERIAL" push src/agent/ "$AGENT_DIR/src/"

echo "Setting permissions..."
adb -s "$SERIAL" shell "chmod +x $AGENT_DIR/src/__main__.py 2>/dev/null || true"

echo ""
echo "Deploy complete!"
echo "Next steps:"
echo "  1. Open Termux app and run the pip/playwright commands above"
echo "  2. Run: ./scripts/tunnel.sh"
echo "  3. Run: ./scripts/start_agent.sh"
echo "  4. On host: pip install -r requirements/host.txt && python -m src.orchestrator.main"