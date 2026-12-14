#!/usr/bin/env bash
set -euo pipefail

SERIAL="192.168.1.3:43197"
AGENT_DIR="/data/local/tmp/ai-agent"

echo "Starting agent on device..."

# Forward WebSocket port (agent <-> orchestrator)
adb -s "$SERIAL" forward --remove tcp:8765
adb -s "$SERIAL" forward tcp:8765 tcp:8765

# Forward Chrome CDP port
adb -s "$SERIAL" forward --remove tcp:9222
adb -s "$SERIAL" forward tcp:9222 tcp:9222

# Start Chrome headless with remote debugging
echo "Launching Chrome headless..."
adb -s "$SERIAL" shell "
    am start -n com.android.chrome/com.google.android.apps.chrome.Main \
        --es 'args' '--remote-debugging-port=9222 --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --user-data-dir=/data/local/tmp/chrome-profile --no-first-run --disable-default-apps' \
        > /dev/null 2>&1 &
    echo \$! > $AGENT_DIR/chrome.pid
"

# Wait for Chrome to start
sleep 3

# Start agent in Termux
echo "Starting agent runtime..."
adb -s "$SERIAL" shell "
    export PATH=\$PATH:/data/data/com.termux/files/usr/bin
    cd $AGENT_DIR/src
    nohup python -m agent > $AGENT_DIR/logs/agent.log 2>&1 &
    echo \$! > $AGENT_DIR/agent.pid
"

# Wait for agent to start
sleep 2

# Verify
echo "Verifying connections..."
adb -s "$SERIAL" forward --list
echo ""
echo "Agent logs: adb -s $SERIAL shell cat $AGENT_DIR/logs/agent.log"
echo "WebSocket: ws://localhost:8765"
echo "Chrome CDP: http://localhost:9222"