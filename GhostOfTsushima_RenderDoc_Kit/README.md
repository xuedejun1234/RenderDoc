# Ghost of Tsushima (对马岛之魂) RenderDoc 注入工具包

参考 `TLOU2_RenderDoc_Kit`（同为 Nixxes 移植引擎）制作，直接调用 `..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test`（补丁版 RenderDoc v1.46，绕过 NVAPI hook 断言/冲突），仅加载 RenderDoc，不修改游戏目录文件。

## 目录结构
- `launch_ghostoftsushima_renderdoc.bat`：启动 `TLOU2_RenderDoc_Kit\RenderDoc_146_Test\qrenderdoc.exe` 并通过 `renderdoccmd.exe capture` 注入 `D:\迅雷云盘\v1053.9.0623.1807\Ghost of Tsushima\Ghost of Tsushima DIRECTORS CUT\GhostOfTsushima.exe`。
- `正常游戏_不加载RenderDoc.bat`：正常启动游戏（`GhostOfTsushima.exe`），不加载 RenderDoc。
- `修复打不开的RDC.bat`：拖放 `.rdc` 文件即可自动诊断并修复回放挂起（`DXGI_ERROR_DEVICE_HUNG` / `DEVICE_REMOVED`），输出 `*_fixed.rdc`。
- `tools/rdc_repair.py`：RDC 诊断与自动二分修复命令行工具（支持 `--diagnose`、`--fix-waits`、`--skip-exec`、`--auto-bisect`、`--verify`）。
- `RDC_REPLAY_HANG_FIX.md`：`ghostoftsushima_frame_frame9422.rdc` 打不开的根因分析与修复记录。
- `skill/rdc-replay-hang-repair/SKILL.md`：供 Agent 复用的 D3D12 RDC 回放挂起诊断与修复 Skill。

## 参数说明
- `--opt-soft-memory-limit 1536`：限制 RenderDoc 内部缓冲内存，减少 D3D12 抓帧时触发 `E_OUTOFMEMORY` 的风险。
- `-nolauncher`：跳过启动器弹窗，直接进入游戏主渲染进程。
- `-noStreamline`：禁用 NVIDIA Streamline（DLSS/DLSS-G/Reflex）拦截，避免与 RenderDoc D3D12 SwapChain Hook 冲突。
- 未使用 `--opt-hook-children`，避免误挂钩 `crs-handler.exe` 等崩溃上报子进程。

## 使用方法
1. 双击运行 `launch_ghostoftsushima_renderdoc.bat`。
2. 等待游戏窗口出现，左上角会显示 RenderDoc 覆盖层（`D3D12`、`F12 / PrintScreen to Capture`）。
3. 在需要分析的画面按下 `F12` 或 `PrintScreen` 抓帧，默认保存至 `%USERPROFILE%\Documents\RenderDocCaptures\ghostoftsushima_frame*.rdc`。
4. 也可在已打开的 `qrenderdoc.exe` 中点击 `File -> Attach to Running Instance` 实时查看和抓帧。
