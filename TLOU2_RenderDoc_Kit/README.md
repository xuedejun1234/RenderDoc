# TLOU2 RenderDoc 注入工具包

## 目录结构
- `RenderDoc_TLOU2/`：基于 `RenderDoc_1.43_64_RE_patched` 的工作副本，已将 `renderdoc.dll` 偏移 `0x1484290` 处的 `nvapi64.dll` 替换为 `nvapiXX.dll`，用于绕过 `ndgi::Adapter::Adapter` 中的 `NVAPI_OK == status` 断言崩溃。
- `launch_tlou2_renderdoc.bat`：一键启动对应补丁版 `qrenderdoc.exe`，并以 `--opt-soft-memory-limit 1536` + `-nolauncher` 启动并注入 `tlou-ii.exe`。
- `scripts/`：本次逆向与排查用到的辅助脚本及反编译记录：
  - `dump_stack.py`：解析 `.dmp` 崩溃转储调用栈
  - `DecompileAdapter.java`：Ghidra 无头精准反编译脚本
  - `check_tlou.py`：PE `.text` 段字符串与全局引用扫描脚本
  - `ghidra_out.txt`：Ghidra 反编译输出记录
  - `proxy_lazy_143.cpp` / `d3d12_lazy.def`：延迟代理测试源码（仅作归档）

## 使用注意事项
- 游戏默认高分辨率（如 2560x1440）+ 高纹理下按 `F12` 易因脏资源过多触发 `E_OUTOFMEMORY`，抓帧前建议先在游戏设置中适当调低分辨率与纹理质量。
- 抓帧输出默认保存在 `C:\Users\admin\Documents\RenderDocCaptures\tlou2_frame*.rdc`。
