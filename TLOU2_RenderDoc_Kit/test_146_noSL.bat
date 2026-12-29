@echo off
setlocal
chcp 65001 >nul
set "RDOC_DIR=%~dp0RenderDoc_146_Test"
set "GAME_DIR=D:\迅雷云盘\TLOU2\The Last of Us"
set "CAP_DIR=%USERPROFILE%\Documents\RenderDocCaptures"
if not exist "%CAP_DIR%\" mkdir "%CAP_DIR%"
set "CAP_PREFIX=%CAP_DIR%\tlou2_frame"

start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-soft-memory-limit 1536 -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%GAME_DIR%\tlou-ii.exe" -nolauncher -noStreamline


