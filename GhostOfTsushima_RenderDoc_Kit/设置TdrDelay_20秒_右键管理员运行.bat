@echo off
echo Setting Windows GPU TDR timeouts to 20 seconds...
reg add "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrDelay /t REG_DWORD /d 20 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers" /v TdrDdiDelay /t REG_DWORD /d 20 /f
if %ERRORLEVEL%==0 (
  echo.
  echo [DONE] TdrDelay=20 and TdrDdiDelay=20 set. Please REBOOT your PC to take effect.
) else (
  echo.
  echo [FAIL] Please right-click this .bat and choose 'Run as administrator'.
)
pause
