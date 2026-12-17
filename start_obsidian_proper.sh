#!/bin/bash
# Start Obsidian with proper flags for headless operation
# and wait for the REST API to be ready

# Kill any existing Obsidian processes
pkill -f "obsidian" 2>/dev/null || true
sleep 2

# Start Obsidian with proper flags for headless operation
# --no-sandbox is needed for headless
# --disable-gpu and --disable-software-rasterizer for headless
# --disable-dev-shm-usage to avoid shared memory issues
# --no-first-run to skip first run dialog
export DISPLAY=:99
export XDG_RUNTIME_DIR=/tmp/runtime-obsidian
mkdir -p /tmp/runtime-obsidian

# Start Xvfb for virtual display
Xvfb :99 -screen 0 1024x768x24 > /dev/null 2>&1 &
sleep 2

# Start Obsidian with the proper flags
~/.local/bin/obsidian \
  --no-sandbox \
  --disable-gpu \
  --disable-software-rasterizer \
  --disable-dev-shm-usage \
  --no-first-run \
  --disable-extensions \
  --disable-background-networking \
  --disable-background-timer-throttling \
  --disable-backgrounding-occluded-windows \
  --disable-renderer-backgrounding \
  --disable-features=TranslateUI \
  --disable-ipc-flooding-protection \
  --no-first-run \
  --disable-default-apps \
  --disable-component-extensions-with-background-pages \
  --disable-extensions-http-throttling \
  --disable-features=TranslateUI,Translate \
  > /tmp/obsidian.log 2>&1 &

echo "Obsidian started, waiting for REST API..."
sleep 10

# Wait for the REST API to be ready
for i in {1..30}; do
  if curl -s http://localhost:27123/ > /dev/null 2>&1; then
    echo "REST API is ready!"
    exit 0
  fi
  echo "Waiting for REST API... ($i/30)"
  sleep 2
done

echo "Timeout waiting for REST API"
exit 1
