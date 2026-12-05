#!/bin/bash
# Starter stemmestyringen og Chrome i fuld skærm på en Mac.
# Læg den ind under Systemindstillinger → Generelt → Log ind-emner, så den starter ved hver opstart.
cd "$(dirname "$0")"
caffeinate -dimsu &                       # hold Mac'en og skærmen vågen (når den er på strøm)
.venv/bin/python server.py >> server.log 2>&1 &
sleep 8
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --kiosk --no-first-run \
  --user-data-dir="$HOME/Library/Application Support/PlexStemmeChrome" \
  --autoplay-policy=no-user-gesture-required --use-fake-ui-for-media-stream \
  --disable-features=Translate --disable-session-crashed-bubble http://localhost:8080 &
