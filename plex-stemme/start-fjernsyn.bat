@echo off
rem Starter stemmestyringen og Chrome i fuld skærm. Læg en genvej til denne fil i
rem Windows' Start-mappe (Win+R, skriv  shell:startup ), så det sker ved hver opstart.
cd /d "%~dp0"
start "" /min ".venv\Scripts\pythonw.exe" server.py
timeout /t 8 /nobreak >nul
set CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe
if not exist "%CHROME%" set CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe
start "" "%CHROME%" --kiosk --no-first-run --user-data-dir="%LOCALAPPDATA%\PlexStemmeChrome" ^
  --autoplay-policy=no-user-gesture-required --use-fake-ui-for-media-stream ^
  --disable-features=Translate --disable-session-crashed-bubble http://localhost:8080
