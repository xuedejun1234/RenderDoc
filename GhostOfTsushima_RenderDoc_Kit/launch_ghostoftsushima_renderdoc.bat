@echo off
setlocal
chcp 65001 >nul
set "RDOC_DIR=%~dp0..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test"
set "GAME_DIR=D:\迅雷云盘\v1053.9.0623.1807\Ghost of Tsushima\Ghost of Tsushima DIRECTORS CUT"
set "GAME_EXE=%GAME_DIR%\GhostOfTsushima.exe"
set "CAP_DIR=%USERPROFILE%\Documents\RenderDocCaptures"
if not exist "%CAP_DIR%\" mkdir "%CAP_DIR%"
set "CAP_PREFIX=%CAP_DIR%\ghostoftsushima_frame"

start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-soft-memory-limit 1536 -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%GAME_EXE%" -nolauncher -noStreamline
endlocal
