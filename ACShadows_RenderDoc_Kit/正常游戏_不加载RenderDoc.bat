@echo off
setlocal
chcp 65001 >nul
set "GAME_DIR=D:\迅雷云盘\刺客信条：影 v1.1.11豪华中文版 全DLC（解压即玩非虚拟机）\ACS"
set "SL_DIR=%GAME_DIR%\NVStreamline\production"
if exist "%SL_DIR%\sl.interposer.dll.rdoc_disabled" if not exist "%SL_DIR%\sl.interposer.dll" (
    ren "%SL_DIR%\sl.interposer.dll.rdoc_disabled" "sl.interposer.dll" >nul 2>&1
)
start "" /D "%GAME_DIR%" "%GAME_DIR%\ACShadows.exe"
endlocal
