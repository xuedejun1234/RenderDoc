@echo off
setlocal
chcp 65001 >nul
set "RDOC_DIR=%~dp0..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test"
if not exist "%RDOC_DIR%\renderdoccmd.exe" set "RDOC_DIR=C:\Program Files\RenderDoc"
set "GAME_DIR=D:\迅雷云盘\刺客信条：影 v1.1.11豪华中文版 全DLC（解压即玩非虚拟机）\ACS"
set "GAME_EXE=%GAME_DIR%\ACShadows.exe"
set "SL_DIR=%GAME_DIR%\NVStreamline\production"
set "SL_DLL=%SL_DIR%\sl.interposer.dll"
set "SL_BAK=%SL_DIR%\sl.interposer.dll.rdoc_disabled"
set "CAP_DIR=%USERPROFILE%\Documents\RenderDocCaptures"
if not exist "%CAP_DIR%\" mkdir "%CAP_DIR%"
set "CAP_PREFIX=%CAP_DIR%\acshadows_frame"

set "SL_DISABLED=0"
if exist "%SL_DLL%" (
    if not exist "%SL_BAK%" (
        ren "%SL_DLL%" "sl.interposer.dll.rdoc_disabled" >nul 2>&1
        if exist "%SL_BAK%" (
            set "SL_DISABLED=1"
            echo [RenderDoc] Temporarily disabled sl.interposer.dll to avoid CreateSwapChain NULL crash.
        ) else (
            echo [Warning] Failed to rename sl.interposer.dll. Is the game already running?
        )
    ) else (
        set "SL_DISABLED=1"
    )
)

start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-soft-memory-limit 1536 -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%GAME_EXE%"

:wait_game
timeout /t 2 /nobreak >nul
tasklist /FI "IMAGENAME eq ACShadows.exe" 2>nul | find /I "ACShadows.exe" >nul
if not errorlevel 1 goto wait_game

if "%SL_DISABLED%"=="1" (
    if exist "%SL_BAK%" if not exist "%SL_DLL%" (
        ren "%SL_BAK%" "sl.interposer.dll" >nul 2>&1
        if exist "%SL_DLL%" (
            echo [RenderDoc] Restored sl.interposer.dll.
        ) else (
            echo [Warning] Could not restore sl.interposer.dll automatically. Run normal launch script after closing game.
        )
    )
)
endlocal
