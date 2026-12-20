@echo off
setlocal
chcp 65001 >nul
set "GAME_DIR=D:\迅雷云盘\v1.0.8\DragonSword  Awakening"
start "" /D "%GAME_DIR%" "%GAME_DIR%\DSClient.exe"
endlocal
