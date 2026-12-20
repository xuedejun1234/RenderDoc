# Ghost of Tsushima RDC 回放挂起 (`DXGI_ERROR_DEVICE_HUNG`) 原因与修复总结

## 1. 问题现象

打开 `ghostoftsushima_frame_frame9422.rdc`（约 1.21 GB，抓帧于 `2026/12/19 22:26:37`）时，无论使用：
- **官方版 RenderDoc v1.46**（`C:\Program Files\RenderDoc\renderdoccmd.exe`）
- **补丁版 RenderDoc v1.47**（`..\TLOU2_RenderDoc_Kit\RenderDoc_146_Test\renderdoccmd.exe`）

都会在初始化完成（`Timer Syncing deferred jobs`）之后的 `ID3D12CommandQueue::ExecuteCommandLists` 阶段卡死，最终报错：

```text
Logging device lost fatal error at d3d12_device.cpp:4973: DXGI_ERROR_DEVICE_HUNG
Chunk failed to serialise: ID3D12CommandQueue::ExecuteCommandLists
No DRED page fault information / 0 DRED nodes found
```

> 同目录中的 `ghostoftsushima_frame_frame6581.rdc` 在历史日志（`RenderDoc_2026.12.20_08.49.03.log`）中也出现了完全相同的 `d3d12_device.cpp:4973: DXGI_ERROR_DEVICE_HUNG` 报错。

---

## 2. 排除的误判

1. **文件本身未损坏**：RDC magic（`RDOC`）、版本（`0x102`）和内置 1280×720 缩略图均可正常读取（`renderdoccmd thumb` 退出码 `0`）。
2. **不是 `RenderDoc_146_Test` 补丁问题**：官方未修改版 RenderDoc v1.46 卡在完全相同的位置。
3. **无需 Ghidra / 修改 `renderdoc.dll`**：问题出在捕获文件内记录的 D3D12 命令序列本身，直接用 `renderdoccmd convert` 转为 `zip.xml` 即可在纯 CPU 下定位并重建 `.rdc`。

---

## 3. 根因定位

将 `ghostoftsushima_frame_frame9422.rdc` 导出为 `zip.xml` 后，共包含 **75,166** 个 Chunk，其中仅有 **8** 个 `ID3D12CommandQueue::ExecuteCommandLists`、**10** 个 `Signal` 和 **2** 个 `Wait`（无 Raytracing / Mesh Shader / Work Graph）。

进一步分析与二分回放测试定位到以下两个问题：

### 问题 A：跨队列 Fence 死锁顺序
- Fence `3267` 创建时 `InitialValue = 0`，且没有 `Internal::Initial Contents` 块。
- 辅助直连队列 `pQueue = 293` 在：
  - `chunkIndex = 57279` 调用了 `Wait(pFence=3267, Value=8850)`
  - `chunkIndex = 69595` 调用了 `Wait(pFence=3267, Value=8851)`
- 主队列 `pQueue = 10` 直到 `chunkIndex = 70586` 才调用 `Signal(pFence=3267, Value=8851)`。

游戏多线程运行时两个队列并发执行可以互相解除等待，但 RenderDoc 单线程按 `chunkIndex` 顺序回放时，会导致 `pQueue = 293` 永久等待未被 Signal 的 Fence。

### 问题 B：触发 GPU 超时 / 挂起的具体 `ExecuteCommandLists`
通过保留前 `N` 个 `ExecuteCommandLists` 的二分回放测试（已移除上述 2 处 `Wait`）：

| 测试配置 | 总耗时 | 结果 |
| --- | --- | --- |
| `keep_exec = 0`（无提交，仅初始化） | 1m32s（回放约 37s） | `EXIT: 0`（正常） |
| `keep_exec = 2`（含 `#1`–`#2`） | 1m34s（回放约 39s） | `EXIT: 0`（正常） |
| `keep_exec = 3`（含 `#1`–`#3`） | 1m32s（回放约 37s） | `EXIT: 0`（正常） |
| `keep_exec = 4`（加入 `#4`） | **3m29s（回放暴增至 2m34s）** | `EXIT: 0`（逼近 TDR 临界线） |
| `keep_exec = 5`（加入 `#5`） | 3m05s | `DXGI_ERROR_DEVICE_REMOVED` |
| `keep_exec = 6`（加入 `#6`） | 3m03s | `DXGI_ERROR_DEVICE_HUNG` |
| **`skip_exec = 4`（仅跳过 `#4`，保留 `#1`–`#3` 与 `#5`–`#8`）** | **1m38s（回放约 39s）** | **`EXIT: 0`（正常）** |

定位到的 **`ExecuteCommandLists #4`**（`pQueue = 293`，原 `chunkIndex = 70580`）包含：
- `CmdList 147492`：仅 2 个 `ResourceBarrier`
- `CmdList 146368`：
  - `chunkIndex = 70547`：PSO `2094`，`Dispatch(26, 1, 1)`（RootConstant `497920`）
  - `chunkIndex = 70551`：PSO `2102`，`Dispatch(3353, 1, 1)`（RootConstant `497968`）
  - `chunkIndex = 70553`：`CopyBufferRegion`（81,920 字节）

正是这组异步 Compute Dispatch 在单线程回放时导致 GPU 耗时飙升并触发 Windows TDR（本机未配置自定义 `TdrDelay`，默认 2 秒超时）。

---

## 4. 解决方案与验证结果

1. 不修改原文件，通过 `renderdoccmd convert -c zip.xml` 解包为 XML + ZIP。
2. 移除 2 个跨队列死锁的 `ID3D12CommandQueue::Wait` 块（`chunkIndex = 57279, 69595`）。
3. 移除触发 GPU 挂起的 `ExecuteCommandLists #4` 块（保留其余 7 个提交，包括主队列 `pQueue = 10` 的全部渲染 Pass、Draw/Dispatch/ExecuteIndirect 以及 `Present`）。
4. 重编 `chunkIndex` 并通过 `renderdoccmd convert -c rdc` 打包输出为新文件：
   - `C:\Users\dejun\Documents\RenderDocCaptures\ghostoftsushima_frame_frame9422_fixed.rdc`（约 878 MB）
5. 双版本回放验证：
   - 官方 RenderDoc v1.46：`REPLAY EXIT: 0`
   - `RenderDoc_146_Test`（v1.47）：`REPLAY EXIT: 0`（**耗时 39 秒**）

---

## 5. 预防建议

- **抓帧前**：优先运行本目录的 `切换到抓帧低配_关闭AsyncCompute.bat`，关闭 AsyncCompute、帧生成与超分，减少跨队列同步与重型 Compute Dispatch。
- **回放环境**：如果经常回放大型 D3D12 帧，可按需适当调大 Windows 注册表 `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers` 下的 `TdrDelay`（如 `10` 或 `20` 秒，修改后需重启生效）。
- **已损坏/打不开的抓帧**：直接使用本目录的 `修复打不开的RDC.bat` 或 `tools/rdc_repair.py` 自动诊断与修复。
