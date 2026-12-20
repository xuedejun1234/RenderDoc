@echo off
setlocal
chcp 65001 >nul
set "RDOC_DIR=C:\Program Files\RenderDoc"
if not exist "%RDOC_DIR%\renderdoccmd.exe" set "RDOC_DIR=%~dp0..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test"
set "GAME_DIR=D:\迅雷云盘\v1.0.8\DragonSword  Awakening"
set "GAME_EXE=%GAME_DIR%\DS\Binaries\Win64\DSClient-Win64-Shipping.exe"
set "CAP_DIR=%USERPROFILE%\Documents\RenderDocCaptures"
if not exist "%CAP_DIR%\" mkdir "%CAP_DIR%"
set "CAP_PREFIX=%CAP_DIR%\dragonsword_frame"

start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-soft-memory-limit 1536 --opt-hook-children -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%GAME_EXE%" -ngxdisable -windowed -ResX=1280 -ResY=720
endlocal
