#!/usr/bin/env bash
set -euo pipefail

SERIAL="192.168.1.3:43197"

echo "Setting up ADB tunnels..."

# Agent WebSocket (device -> host)
adb -s "$SERIAL" forward --remove tcp:8765
adb -s "$SERIAL" forward tcp:8765 tcp:8765
echo "  ws://localhost:8765  <-  Agent WebSocket"

# Chrome CDP (device -> host)
adb -s "$SERIAL" forward --remove tcp:9222
adb -s "$SERIAL" forward tcp:9222 tcp:9222
echo "  http://localhost:9222  <-  Chrome DevTools Protocol"

# Optional: Termux API
adb -s "$SERIAL" forward --remove tcp:8766
adb -s "$SERIAL" forward tcp:8766 tcp:8766
echo "  localhost:8766  <-  Termux:API (if running)"

# Optional: Reverse forward (host -> device)
adb -s "$SERIAL" reverse --remove tcp:8080
adb -s "$SERIAL" reverse tcp:8080 tcp:8080
echo "  Device:8080  ->  Host:8080  (reverse)"

echo ""
echo "Active forwards:"
adb -s "$SERIAL" forward --list
echo ""
echo "Active reverses:"
adb -s "$SERIAL" reverse --list