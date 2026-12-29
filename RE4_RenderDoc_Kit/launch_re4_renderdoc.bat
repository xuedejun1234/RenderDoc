@echo off
setlocal
chcp 65001 >nul
set "RDOC_DIR=%~dp0..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test"
if not exist "%RDOC_DIR%\renderdoccmd.exe" set "RDOC_DIR=C:\Program Files\RenderDoc"
set "GAME_DIR=D:\迅雷云盘\XY6049\Launcher"
set "LAUNCHER_EXE=%GAME_DIR%\Launcher.exe"
set "RF_DLL=%GAME_DIR%\dinput8.dll"
set "RF_BAK=%GAME_DIR%\dinput8.dll.rdoc_disabled"
set "CAP_DIR=%USERPROFILE%\Documents\RenderDocCaptures"
if not exist "%CAP_DIR%\" mkdir "%CAP_DIR%"
set "CAP_PREFIX=%CAP_DIR%\re4_frame"

if not exist "%LAUNCHER_EXE%" (
    echo [Error] Launcher.exe not found: "%LAUNCHER_EXE%"
    pause
    exit /b 1
)

set "RF_DISABLED=0"
if exist "%RF_DLL%" (
    if not exist "%RF_BAK%" (
        ren "%RF_DLL%" "dinput8.dll.rdoc_disabled" >nul 2>&1
        if exist "%RF_BAK%" (
            set "RF_DISABLED=1"
            echo [RenderDoc] Temporarily disabled REFramework ^(dinput8.dll^) to avoid D3D12 hook crash.
        ) else (
            echo [Warning] Failed to rename dinput8.dll. Is the game already running?
        )
    ) else (
        set "RF_DISABLED=1"
    )
)

echo [RenderDoc] Using RenderDoc from: %RDOC_DIR%
echo [RenderDoc] Launching "%LAUNCHER_EXE%" with --opt-hook-children ^(do NOT close this window until game exits^)...
start "" "%RDOC_DIR%\qrenderdoc.exe"
"%RDOC_DIR%\renderdoccmd.exe" capture --opt-hook-children --opt-soft-memory-limit 1536 -d "%GAME_DIR%" -c "%CAP_PREFIX%" "%LAUNCHER_EXE%"

:wait_start
timeout /t 2 /nobreak >nul
tasklist /FI "IMAGENAME eq re4.exe" 2>nul | find /I "re4.exe" >nul
if not errorlevel 1 goto wait_game
tasklist /FI "IMAGENAME eq Launcher.exe" 2>nul | find /I "Launcher.exe" >nul
if not errorlevel 1 goto wait_start
goto restore_rf

:wait_game
timeout /t 2 /nobreak >nul
tasklist /FI "IMAGENAME eq re4.exe" 2>nul | find /I "re4.exe" >nul
if not errorlevel 1 goto wait_game

:restore_rf
if "%RF_DISABLED%"=="1" (
    if exist "%RF_BAK%" if not exist "%RF_DLL%" (
        ren "%RF_BAK%" "dinput8.dll" >nul 2>&1
        if exist "%RF_DLL%" (
            echo [RenderDoc] Restored REFramework ^(dinput8.dll^).
        ) else (
            echo [Warning] Could not restore dinput8.dll automatically. Run normal launch script after closing game.
        )
    )
)
endlocal
