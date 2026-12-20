---
name: rdc-replay-hang-repair
description: 诊断并修复 RenderDoc D3D12 抓帧（.rdc）在回放时触发 DXGI_ERROR_DEVICE_HUNG / DXGI_ERROR_DEVICE_REMOVED（常见于 d3d12_device.cpp:4973 ExecuteCommandLists）的问题。优先通过 zip.xml 定位跨队列 Fence 死锁与异常 ExecuteCommandLists，而非盲目修改 renderdoc.dll。
---

# D3D12 RDC 回放挂起诊断与修复

当 RenderDoc 打开 `.rdc` 时在 `Timer Syncing deferred jobs` 之后报错 `DXGI_ERROR_DEVICE_HUNG` 或 `DXGI_ERROR_DEVICE_REMOVED`（`ID3D12CommandQueue::ExecuteCommandLists`），按以下顺序定位与修复。全程**不覆盖原 `.rdc` 文件**，修复结果输出为 `*_fixed.rdc`。

## 1. 先排除文件损坏与版本差异

1. 用 `renderdoccmd thumb --out thumb.png <file.rdc>` 验证文件头与缩略图是否完整；若退出码为 `0`，说明 `.rdc` 容器本身未损坏。
2. 查看 `%TEMP%\RenderDoc\` 最新日志，确认报错阶段是否在 `Total deferred CPU time` / `Timer Syncing deferred jobs` 之后的 `ExecuteCommandLists`。
3. 用官方原版 RenderDoc（如 `C:\Program Files\RenderDoc\renderdoccmd.exe`）做一次对比回放。若官方版也卡在同一位置，说明问题在捕获的 D3D12 命令序列本身，**无需动 Ghidra 或给 `renderdoc.dll` 打补丁**。

## 2. 使用 `rdc_repair.py` 诊断跨队列 Fence 与提交列表

配套工具位于本工具包的 `tools/rdc_repair.py`（仅依赖 Python 标准库与 `renderdoccmd.exe`）。

```powershell
# 仅诊断，不生成修复文件
python tools/rdc_repair.py "<path\to\capture.rdc>" --diagnose

# 自动移除死锁 Wait 并二分定位挂起的 ExecuteCommandLists，输出 *_fixed.rdc
python tools/rdc_repair.py "<path\to\capture.rdc>" --auto-bisect --timeout 90

# 手动移除死锁 Wait 并跳过指定 ExecuteCommandLists（1-based 编号），同时校验回放
python tools/rdc_repair.py "<path\to\capture.rdc>" --fix-waits --skip-exec 4 --verify
```

工具内部执行流程：
1. 调用 `renderdoccmd convert -c zip.xml` 解包（纯 CPU/磁盘操作，不触碰 GPU）。
2. 解析 `CreateCommandQueue`、`CreateFence`、`Internal::Initial Contents`、`Wait`、`Signal`、`ExecuteCommandLists`，标出 `Wait` 早于 `Signal` 或等待未初始化 Fence 的死锁块。
3. 若移除死锁 `Wait` 后仍挂起，先验证 `keep_exec_max=0`（纯初始化）能否通过；确认初始化健康后，二分查找触发挂起/超时的 `ExecuteCommandLists` 并跳过，重编 `chunkIndex`。
4. 调用 `renderdoccmd convert -c rdc` 打包新文件，并用 `renderdoccmd replay -l 1` 验证退出码为 `0`。
5. 默认自动清理临时 `zip.xml` / `zip` 文件（排查时可加 `--keep-temp`）。

## 3. 精细排查（可选）

- 如果不想跳过整个 `ExecuteCommandLists`（例如其中同时包含 `CopyBufferRegion` 和问题 `Dispatch`），可加 `--keep-temp` 后查看对应 `CmdList` 内的 `Dispatch` / `ExecuteIndirect` 块，仅移除异常指令后重新打包。
- 若多份抓帧频繁出现回放超时，检查 Windows 注册表 `HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers` 的 `TdrDelay`（默认 2 秒），抓帧前优先使用 `切换到抓帧低配_关闭AsyncCompute.bat` 关闭 AsyncCompute 与帧生成。

## 已验证案例

### 《对马岛之魂》（`ghostoftsushima_frame_frame9422.rdc`）
- **现象**：官方 v1.46 与 `RenderDoc_146_Test`（v1.47）均在 `d3d12_device.cpp:4973` 触发 `DXGI_ERROR_DEVICE_HUNG`。
- **诊断**：共 8 个 `ExecuteCommandLists`。辅助队列 `pQueue=293` 在 `chunkIndex=57279/69595` 调用 `Wait(Fence=3267, 8850/8851)`，早于主队列 `pQueue=10` 在 `chunkIndex=70586` 的 `Signal(3267, 8851)`；同时 `ExecuteCommandLists #4`（`CmdList 146368` 的两次 Compute `Dispatch`）导致回放暴增至 2 分 34 秒并触发 TDR。
- **修复**：移除上述 2 个 `Wait` 与 `ExecuteCommandLists #4`，保留其余 7 个提交与主队列完整渲染帧，输出 `ghostoftsushima_frame_frame9422_fixed.rdc`。
- **验证**：官方 v1.46 与 `RenderDoc_146_Test`（v1.47）均回放通过（`EXIT: 0`，v1.47 耗时 39 秒）。
