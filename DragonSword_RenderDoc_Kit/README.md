# DragonSword: Awakening RenderDoc 注入工具包

参考 `TLOU2_RenderDoc_Kit` 结构制作，用于向《DragonSword: Awakening》（UE 5.3 / D3D12）一键注入 RenderDoc 并抓帧。

## 目录结构
- `launch_dragonsword_renderdoc.bat`：一键启动 RenderDoc GUI（`C:\Program Files\RenderDoc\qrenderdoc.exe`，v1.46）并通过 `renderdoccmd.exe capture` 注入 `DS\Binaries\Win64\DSClient-Win64-Shipping.exe`。
- `launch_dragonsword_renderdoc_720p.bat`：同上，但附加 `-windowed -ResX=1280 -ResY=720`，显著降低 D3D12 抓帧时的显存占用，避免高分辨率下抓帧 OOM。
- `正常游戏_不加载RenderDoc.bat`：正常启动游戏（`DSClient.exe`），不加载 RenderDoc。

## 参数说明
- `--opt-soft-memory-limit 1536`：限制 RenderDoc 内部缓冲内存，减少 UE5 场景下抓帧触发 `E_OUTOFMEMORY` 的风险。
- `--opt-hook-children`：兼容子进程挂钩。
- `-ngxdisable`：禁用 NVIDIA NGX / DLSS / Streamline 插帧拦截，防止与 RenderDoc D3D12 SwapChain Hook 冲突。
- 原版 RenderDoc v1.46 已实测可直接挂钩本游戏 D3D12 设备与窗口 SwapChain，无需修改 `renderdoc.dll`。

## 使用方法
1. 双击运行 `launch_dragonsword_renderdoc.bat`（或显存吃紧时用 `launch_dragonsword_renderdoc_720p.bat`）。
2. 等待游戏窗口出现，左上角会显示 RenderDoc 覆盖层（`D3D12`、`F12 / PrintScreen to Capture`）。
3. 在需要分析的画面（例如角色界面或战斗场景）按下 `F12` 或 `PrintScreen` 抓帧。
4. 抓帧文件默认保存至 `%USERPROFILE%\Documents\RenderDocCaptures\dragonsword_frame*.rdc`，也可在已打开的 `qrenderdoc.exe` 中点击 `File -> Attach to Running Instance` 实时查看和触发抓帧。
