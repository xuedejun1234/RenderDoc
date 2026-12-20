@echo off
setlocal
chcp 65001 >nul
set "GAME_DIR=D:\迅雷云盘\TLOU2\The Last of Us"
start "" /D "%GAME_DIR%" "%GAME_DIR%\tlou-ii.exe" -nolauncher
