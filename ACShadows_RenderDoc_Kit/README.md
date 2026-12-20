# Assassin's Creed Shadows (刺客信条：影) RenderDoc 注入工具包

优先使用 `..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test`（当前为 v1.47.0.0；回退 `C:\Program Files\RenderDoc` v1.46），不永久修改游戏目录文件。

## 崩溃原因与修复说明
- 直接注入 RenderDoc 时，`ACShadows.exe` 会加载 `NVStreamline\production\sl.interposer.dll`（NVIDIA Streamline）。
- RenderDoc 钩住 DXGI/D3D12 后，经过 `sl.interposer.dll` 转发的 `IDXGIFactory::CreateSwapChain` 会报错 `Creating swap chain with non-hooked device!`，并返回 `E_NOINTERFACE (0x80004002)` 且 `*ppSwapChain = NULL`。
- 游戏未检查返回值，在 `ACShadows.exe+0x21b8a5b` 直接解引用空指针 `mov rax, [rcx]`（`0xC0000005`）导致闪退。
- 启动脚本会在抓帧期间临时将 `sl.interposer.dll` 重命名为 `sl.interposer.dll.rdoc_disabled`，游戏退出后自动还原，不影响正常游玩时的 DLSS / 帧生成 / Reflex。

## 目录结构
- `launch_acshadows_renderdoc.bat`：临时禁用 `sl.interposer.dll` -> 启动 `qrenderdoc.exe` 并通过 `renderdoccmd.exe capture` 注入 `ACShadows.exe` -> 等待游戏退出后自动还原 `sl.interposer.dll`。
- `正常游戏_不加载RenderDoc.bat`：若上次异常中断导致 `sl.interposer.dll` 未还原会自动恢复，然后正常启动游戏。

## 参数说明
- `--opt-soft-memory-limit 1536`：限制 RenderDoc 内部缓冲内存，减少 D3D12 场景抓帧时触发 `E_OUTOFMEMORY` 的风险。
- 如遇显存紧张，建议在抓帧前适当调低分辨率或纹理质量。

## 使用方法
1. 双击运行 `launch_acshadows_renderdoc.bat`（**请勿在游戏运行期间提前关闭黑框窗口**，以便退出后自动还原 `sl.interposer.dll`）。
2. 等待游戏窗口出现，左上角会显示 RenderDoc 覆盖层（`D3D12`、`F12 / PrintScreen to Capture`）。
3. 按 `F12` 或 `PrintScreen` 抓帧，默认保存至 `%USERPROFILE%\Documents\RenderDocCaptures\acshadows_frame*.rdc`。
