---
name: renderdoc-injection
description: 在 Windows 上用 RenderDoc 接入指定的本地应用并验证 GPU 抓帧。适用于 Steam 或启动器接力启动、Live Capture 掉线、覆盖层缺失，以及用 RenderDoc MCP 验证 RDC。
---

# RenderDoc 接入与抓帧

以最终渲染进程生成可打开的 .rdc 为完成条件。客户端握手、模块加载、创建设备和写盘需要分别核对。

## 诊断进程链

1. 确定目标应用的正常入口、工作目录和 RenderDoc 版本。先用 Launch Application 测试。目标有启动器时，启用 Capture Child Processes。
2. 对照 RenderDoc 临时日志、实际游戏窗口 PID、父 PID 与模块列表。Steam 场景再查 Steam 安装目录下 logs 中的 console_log.txt 和 gameprocess_log.txt。比较时间、PID 和 AppID，识别启动器是否退出，以及谁创建了最终窗口。
3. 最终进程有 D3D12 模块却未加载 RenderDoc 时，先修正启动链。D3D12 设备已初始化后，直接附加到游戏通常太晚。如果模块已加载且游戏随即崩溃，对照 Windows 应用事件和转储，再决定是否做版本对照。

## Steam 接力启动

当日志确认 Steam 另起了渲染进程，先让 Steam 正常启动并完成登录，再通过 RenderDoc 接入已运行的 Steam，启用子进程捕获。目标游戏应在此之前退出。随后让 Steam 按自己的正常流程启动指定游戏，测试期间只启动该目标。

可使用同版本 RenderDoc 的 **Inject into Process** 界面，或用 renderdoccmd 的 inject 子命令指定 Steam PID 和 opt-hook-children 选项。先通过本机帮助核对参数。Steam 启动使用库中的游玩入口，或向已运行的 Steam 提交 applaunch 和已验证的 AppID。保持现有身份验证和系统安全设置。

结合 Launched as ID、日志和模块路径验证接入结果。部分版本会以非零退出码返回目标连接标识，单凭退出码可能误判并重复接入。等待游戏窗口出现后，核对实际 PID 加载了同版本 RenderDoc，且日志记录该 PID 创建图形设备。需要从 RenderDoc 界面手动连接时，用 File → Attach to Running Instance 选实际游戏目标。

如果把 Steam 冷启动放进 RenderDoc 后影响辅助进程，先恢复 Steam 正常启动，再测一次上述顺序。遇到重复崩溃或权限错误时记录具体阻塞，避免重复同一次测试。

## 验证抓帧

- 在目标画面用 Print Screen、F12 或 Live Capture 的 Capture Frame。Steam 截图与 RenderDoc 的 RDC 应通过文件和写盘日志区分。
- 子进程抓帧的文件名前缀可能继承启动进程。按写入时间、帧号和 PID 确认新文件，需要时复制到持久目录。
- 通过 RenderDoc MCP 的 get_capture_status 核对路径，使用 open_capture 打开新文件，再用 get_frame_summary 验证 API 与绘制统计。loaded: false 表示当前未加载抓帧。
- 测试结束后，临时接入可随 Steam 正常退出而结束。先保存需要保留的抓帧。

## NvAPI 断言崩溃与二进制/Dump 定位

当 RenderDoc 已加载但游戏在创建 D3D12 设备或渲染初始化阶段闪退时，按以下顺序定位真实根因，避免被崩溃收集器的二次异常误导：

1. **区分原始异常与二次崩溃**：
   - 若 Windows 事件日志或 CrashDump 指向崩溃遥测/日志收集函数（且 `AdapterTable` 等全局表为空），说明真实异常发生在更早的栈帧。
   - 解析 `%LOCALAPPDATA%\CrashDumps\*.dmp` 的 `ThreadListStream` 与 `MemoryListStream`，沿着 `crs-client.dll` / 断言处理函数向下追溯原始调用栈，提取栈上残留的断言字符串与函数地址。
2. **用 Ghidra 无头反编译确认分支**：
   - 对大型 PE（50MB+）无需全量自动分析，可用 `analyzeHeadless.bat <projDir> <projName> -import <exe> -noanalysis` 导入后，编写 Java `GhidraScript` 对目标偏移执行 `DisassembleCommand` + `DecompInterface` 精准反编译（注意 Ghidra 工程路径不能包含以 `.` 开头的目录名）。
3. **绕过 `NVAPI_OK == status` 类断言**：
   - 部分游戏检测到 NVIDIA 显卡（`0x10de`）后会强制断言 `NvAPI_Initialize` / `NvAPI_EnumPhysicalGPUs` 返回 `NVAPI_OK`。RenderDoc 默认在 `nvapi_hooks.cpp` 中拦截 `nvapi64.dll` 并对查询接口返回 `NULL`；仅在 `renderdoc.conf` 设 `NV.BlockNVAPI = true` 仍会返回非 `NVAPI_OK` 错误码并触发断言。
   - **做法**：复制一份 RenderDoc（如使用 RE 补丁版 `RenderDoc_1.43_64_RE_patched`），在副本的 `renderdoc.dll` 中搜索 ASCII 字符串 `nvapi64.dll`（`RegisterLibraryHook` 注册目标）并原地替换为无效名（如 `nvapiXX.dll`），使游戏直接调用真实 `nvapi64.dll` 而 D3D12/DXGI Hook 保持生效；原游戏文件与原版 RenderDoc 均无需修改。
4. **抓帧时 `E_OUTOFMEMORY` 处理**：
   - 若进入游戏正常但按 `F12` 崩溃，且 RenderDoc 日志出现 `d3d12_initstate.cpp: Couldn't create readback buffer: E_OUTOFMEMORY` / `initial state heap #... E_OUTOFMEMORY`，说明高分辨率+高纹理下脏资源过多导致拷贝初始状态堆耗尽物理内存或页面文件。
   - **做法**：启动时附加 `--opt-soft-memory-limit 1536`（勿开启 `Ref all Resources`），并在游戏内先降低分辨率（如 `1280x720`）与纹理质量再按 `F12` 抓帧。

## 已验证案例

### 案例 1：《鬼灭之刃 火之神血风谭 2》
《鬼灭之刃 火之神血风谭 2》的 Steam AppID 是 2928600。RenderDoc 直接启动 APK2.exe 时，先握手并发现 APK2-Win64-Shipping.exe 子进程，随后连接断开。Steam 日志显示客户端接到该游戏的启动请求并创建另一组进程。实际游戏窗口的进程已经加载 D3D12，但没有 RenderDoc。Steam 即使起初关闭，游戏也会把它启动起来。

REA 确认 APK2.exe 是启动壳。改走 Steam 子进程捕获的依据来自运行时 PID、日志与模块。实测先正常启动 Steam，再接入 Steam 并启用子进程捕获，最后从 Steam 启动游戏。最终渲染进程加载了 RenderDoc，第 455 帧写出有效 RDC。MCP 读到 D3D12、43 次绘制、10 次计算调度和 76 张纹理。

### 案例 2：《最后生还者2 重制版》（`tlou-ii.exe`）
- **现象**：原版 RenderDoc 1.46 直接注入会在启动阶段崩溃（`0xc0000005` 于 `tlou-ii.exe + 0x1291b09`）；改用 `RenderDoc_1.43_64_RE_patched` 可打开启动器，但点击游玩后仍在同一位置触发 `0x80000003` 断点。
- **定位**：解析 `tlou-ii.exe.*.dmp` 调用栈发现 `0x1291b09` 只是 `crs-client` 遥测收集阶段读取空 `AdapterTable`（`0x144262308`）引发的二次崩溃；原始触发点位于更早栈帧 `0x141575958`（Ghidra 反编译 `ndgi::Adapter::Adapter` @ `0x141574d80`），因 `VendorId == 0x10de` 时调用 `NvAPI_EnumPhysicalGPUs` 被 RenderDoc 拦截返回非 `NVAPI_OK`，触发 `NVAPI_OK == status` 断言。
- **解决**：复制 `RenderDoc_1.43_64_RE_patched` 至工作副本，将 `renderdoc.dll` 偏移 `0x1484290` 处的 `nvapi64.dll` 改为 `nvapiXX.dll`，配合 `renderdoccmd.exe capture --opt-soft-memory-limit 1536 ... tlou-ii.exe -nolauncher` 启动。游戏成功完成 2560x1440 SwapChain 与 PSO 管线初始化，RenderDoc 日志确认挂载 `Adding D3D12 frame capturer`。

参考 [RenderDoc 抓帧文档](https://github.com/baldurk/renderdoc/blob/v1.x/docs/how/how_capture_frame.rst) 和 [子进程捕获说明](https://github.com/baldurk/renderdoc/blob/v1.x/docs/window/capture_attach.rst#child-processes)。
