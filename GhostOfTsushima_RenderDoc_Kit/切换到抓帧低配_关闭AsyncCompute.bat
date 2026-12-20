@echo off
setlocal
chcp 65001 >nul
set "REG_KEY=HKCU\Software\Sucker Punch Productions\Ghost of Tsushima DIRECTOR'S CUT\Graphics"
if not exist "%~dp0backup_graphics_settings.reg" (
  reg export "%REG_KEY%" "%~dp0backup_graphics_settings.reg" /y >nul
)
reg add "%REG_KEY%" /v AsyncCompute /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v Fullscreen /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ExclusiveFullscreen /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v WindowWidth /t REG_DWORD /d 1280 /f >nul
reg add "%REG_KEY%" /v WindowHeight /t REG_DWORD /d 720 /f >nul
reg add "%REG_KEY%" /v UserWindowWidth /t REG_DWORD /d 1280 /f >nul
reg add "%REG_KEY%" /v UserWindowHeight /t REG_DWORD /d 720 /f >nul
reg add "%REG_KEY%" /v TextureQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v TextureFiltering /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ShadowQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v AmbientOcclusionQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v VolumetricFogQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ScreenSpaceReflections /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ScreenSpaceShadows /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ParticleLighting /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v HairQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v LevelOfDetail /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v TerrainDetail /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v DOFQuality /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v ReflexMode /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v DLSSG /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v FrameGen /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v UpscaleMethod /t REG_DWORD /d 0 /f >nul
reg add "%REG_KEY%" /v AA /t REG_DWORD /d 0 /f >nul
echo 已切换到 RenderDoc 抓帧低配（已关闭 AsyncCompute、720p 窗口、最低纹理/阴影/反射）。
endlocal
