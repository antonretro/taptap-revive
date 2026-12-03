#!/bin/bash
# Light Studio - Mac hub. Double-click to start. Keeps the Mac awake while running.
cd "$(dirname "$0")"
python3 -c "import aiohttp, numpy" 2>/dev/null || python3 -m pip install --user -r requirements.txt
(sleep 2; open http://localhost:8765) &
caffeinate -dims python3 server.py
