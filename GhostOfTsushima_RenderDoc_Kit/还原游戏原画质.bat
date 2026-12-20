@echo off
setlocal
chcp 65001 >nul
if not exist "%~dp0backup_graphics_settings.reg" (
  echo 未找到 backup_graphics_settings.reg 备份文件。
  pause
  exit /b 1
)
reg import "%~dp0backup_graphics_settings.reg"
echo 已还原《对马岛之魂》原始画质设置。
endlocal
