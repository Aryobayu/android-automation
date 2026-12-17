#!/usr/bin/env python3
"""
Start Obsidian Local REST API server programmatically
"""
import asyncio
import sys
import os

# Add the plugin path
plugin_path = os.path.expanduser("~/.config/obsidian/plugins/obsidian-local-rest-api")
sys.path.insert(0, plugin_path)

async def start_server():
    # Import the plugin's server module
    from src.serverBinding import listenServer
    from src.serverState import ServerState
    from src.certificates import generateCryptoSettings
    from src.requestHandler import RequestHandler
    from modules.config import load_config
    from modules.device import Device
    
    cfg = load_config()
    device = Device(cfg)
    
    # Create settings object similar to what the plugin expects
    settings = {
        "port": 27123,
        "host": "127.0.0.1",
        "https": False,
        "cors": True,
        "readOnly": False,
        "apiKey": "456699e90b35908b916f3d4d0596fd91ca505df422d390df4b28e7205b3b9f0c",
        "apiKeyHeader": "Authorization",
        "apiKeyPrefix": "Bearer ",
        "mcp": True,
        "mcpPort": 27124,
        "mcpHost": "127.0.0.1",
        "crypto": None,  # Will be generated
        "apiKey": "456699e90b35908b916f3d4d0596fd91ca505df422d390df4b28e7205b3b9f0c",
        "apiKeyHeader": "Authorization",
        "apiKeyPrefix": "Bearer ",
        "mcpPort": 27124,
        "mcpHost": "127.0.0.1",
    }
    
    # Generate crypto settings if needed
    from src.certificates import generateCryptoSettings
    if not settings.get("crypto"):
        settings["crypto"] = generateCryptoSettings({})
    
    # Start the server
    await listenServer(settings, None)  # requestHandler can be None for now
    
    print("Server started on port 27123")
    
    # Keep running
    while True:
        await asyncio.sleep(1)

if __name__ == "__main__":
    asyncio.run(start_server())
