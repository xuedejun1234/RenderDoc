@echo off
setlocal
chcp 65001 >nul

set "TOOL=%~dp0tools\rdc_repair.py"
set "PY=C:\Users\dejun\AppData\Local\Python\bin\python.exe"
if not exist "%PY%" set "PY=python"

set "RDC_FILE=%~1"
if "%RDC_FILE%"=="" (
  echo ============================================
  echo   Ghost of Tsushima RDC 自动诊断与修复工具
  echo ============================================
  echo 请将打不开的 .rdc 文件拖放到此脚本上，或直接输入完整路径：
  set /p "RDC_FILE=RDC 路径: "
)

set "RDC_FILE=%RDC_FILE:"=%"
if "%RDC_FILE%"=="" (
  echo 未提供文件路径，已退出。
  pause
  exit /b 1
)

if not exist "%RDC_FILE%" (
  echo 文件不存在: "%RDC_FILE%"
  pause
  exit /b 1
)

echo.
echo 正在自动诊断并二分定位修复（不会改动原文件，结果保存为 *_fixed.rdc）...
echo 提示：过程需要解包/打包 zip.xml，耗时约 3~10 分钟，请耐心等待。
echo.

"%PY%" "%TOOL%" "%RDC_FILE%" --auto-bisect --timeout 90
set "EC=%ERRORLEVEL%"

echo.
if "%EC%"=="0" (
  echo [完成] 已生成可打开的 *_fixed.rdc 文件（位于原文件同目录）。
) else (
  echo [失败] 退出码 %EC%，请查看上方诊断信息，或手动尝试 --diagnose / --skip-exec。
)
pause
endlocal
