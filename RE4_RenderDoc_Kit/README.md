# Resident Evil 4 Remake (生化危机4 重制版) RenderDoc 注入工具包

优先使用 `..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test`（v1.47.0.0；回退 `C:\Program Files\RenderDoc`），不修改 `re4.exe` 本体。

## 根因与修复说明
- 游戏目录 `D:\迅雷云盘\XY6049\Launcher` 中的 `Launcher.exe`（ColdClientLoader）会注入 `extra_dlls\` 并拉起子进程 `re4.exe`。
- `re4.exe` 经过加壳/DRM 保护，且 `d3d12.dll` 为运行时动态加载；游戏通过非静态 IAT 路径调用 `CreateDXGIFactory*` 与 `D3D12CreateDevice`，导致 RenderDoc 默认的 IAT Hook 无法拦截到 D3D12 设备创建（日志出现 `Creating swap chain with non-hooked device!` 且无覆盖层）。
- 解决方案：在 `D:\迅雷云盘\XY6049\Launcher\extra_dlls\` 中放置轻量级内联桥接 DLL（`rdoc_re4_bridge.dll`，源码见 `src\rdoc_re4_bridge.c`）：
  - 若未检测到 `renderdoc.dll`（正常游玩时），DLL 立即返回、完全不生效，零性能开销。
  - 若检测到 `renderdoc.dll`（通过本工具包启动时），通过 `LdrRegisterDllNotification` 在 `dxgi.dll` / `d3d12.dll` 加载瞬间安装内联跳板，将 `CreateDXGIFactory*`、`D3D12CreateDevice`、`D3D12GetInterface`、`D3D12GetDebugInterface` 路由至 RenderDoc 钩子。

## 目录结构
- `launch_re4_renderdoc.bat`：启动 `qrenderdoc.exe`，并通过 `renderdoccmd.exe capture --opt-hook-children --opt-soft-memory-limit 1536` 注入 `Launcher.exe` -> `re4.exe`。
- `正常游戏_不加载RenderDoc.bat`：正常启动 `Launcher.exe`（不加载 RenderDoc，`rdoc_re4_bridge.dll` 自动静默）。
- `src\rdoc_re4_bridge.c` / `bin\rdoc_re4_bridge.dll`：内联桥接 DLL 源码与备份（已部署至 `D:\迅雷云盘\XY6049\Launcher\extra_dlls\rdoc_re4_bridge.dll`）。

## 使用方法
1. 双击运行 `launch_re4_renderdoc.bat`。
2. 等待游戏窗口（`BIOHAZARD RE:4`）出现，左上角会显示 RenderDoc 覆盖层（`D3D12`、`F12 / PrintScreen to Capture`）。
3. 按 `F12` 或 `PrintScreen` 抓帧，默认保存至 `%USERPROFILE%\Documents\RenderDocCaptures\re4_frame*.rdc`。
4. 抓帧文件较大（约 1 GB 左右），如遇显存紧张，建议在游戏设置中适当降低分辨率与纹理质量。
