@echo off
setlocal
chcp 65001 >nul
set "GAME_DIR=D:\迅雷云盘\XY6049\Launcher"
if exist "%GAME_DIR%\dinput8.dll.rdoc_disabled" if not exist "%GAME_DIR%\dinput8.dll" (
    ren "%GAME_DIR%\dinput8.dll.rdoc_disabled" "dinput8.dll" >nul 2>&1
)
start "" /D "%GAME_DIR%" "%GAME_DIR%\Launcher.exe"
endlocal
