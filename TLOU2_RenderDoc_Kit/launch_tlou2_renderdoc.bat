@echo off
setlocal
set "RDOC_DIR=%~dp0RenderDoc_TLOU2"
set "GAME_DIR=E:\TLOU\A9254(1)\The Last of Us"
set "CAP_PREFIX=C:\Users\admin\Documents\RenderDocCaptures\tlou2_frame"

start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-soft-memory-limit 1536 -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%GAME_DIR%\tlou-ii.exe" -nolauncher
