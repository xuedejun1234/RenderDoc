#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static CRITICAL_SECTION g_lock;

static void log_msg(const char *fmt, ...) {
    char path[MAX_PATH];
    DWORD n = GetTempPathA(MAX_PATH, path);
    if (n == 0 || n >= MAX_PATH - 32) return;
    strcat(path, "rdoc_re4_bridge.log");
    FILE *f = fopen(path, "a");
    if (!f) return;
    va_list ap;
    va_start(ap, fmt);
    fprintf(f, "[PID %lu] ", (unsigned long)GetCurrentProcessId());
    vfprintf(f, fmt, ap);
    fprintf(f, "\n");
    va_end(ap);
    fclose(f);
}

// Walk PE export table directly to get the REAL export address (bypassing RenderDoc's GetProcAddress hook)
static void *get_real_export(HMODULE mod, const char *name) {
    if (!mod) return NULL;
    uint8_t *base = (uint8_t *)mod;
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return NULL;
    IMAGE_NT_HEADERS64 *nt = (IMAGE_NT_HEADERS64 *)(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return NULL;
    IMAGE_DATA_DIRECTORY expDir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXPORT];
    if (!expDir.VirtualAddress || !expDir.Size) return NULL;
    IMAGE_EXPORT_DIRECTORY *exp = (IMAGE_EXPORT_DIRECTORY *)(base + expDir.VirtualAddress);
    uint32_t *names = (uint32_t *)(base + exp->AddressOfNames);
    uint16_t *ords  = (uint16_t *)(base + exp->AddressOfNameOrdinals);
    uint32_t *funcs = (uint32_t *)(base + exp->AddressOfFunctions);
    for (uint32_t i = 0; i < exp->NumberOfNames; i++) {
        const char *ename = (const char *)(base + names[i]);
        if (strcmp(ename, name) == 0) {
            uint32_t rva = funcs[ords[i]];
            if (rva >= expDir.VirtualAddress && rva < expDir.VirtualAddress + expDir.Size)
                return NULL;
            return base + rva;
        }
    }
    return NULL;
}

static uint8_t *g_tramp_page = NULL;
static size_t g_tramp_off = 0;

static void *install_detour(void *real_fn, void *bridge_fn, size_t steal_len) {
    if (!real_fn || !bridge_fn || steal_len < 14 || steal_len > 32) return NULL;
    // Check if already patched with FF 25 00 00 00 00
    uint8_t *p = (uint8_t *)real_fn;
    if (p[0] == 0xFF && p[1] == 0x25 && *(uint32_t *)(p + 2) == 0 && *(uint64_t *)(p + 6) == (uint64_t)bridge_fn) {
        return NULL; // already hooked
    }
    if (!g_tramp_page || g_tramp_off + 64 > 4096) {
        g_tramp_page = (uint8_t *)VirtualAlloc(NULL, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
        g_tramp_off = 0;
        if (!g_tramp_page) return NULL;
    }
    uint8_t *tramp = g_tramp_page + g_tramp_off;
    memcpy(tramp, real_fn, steal_len);
    tramp[steal_len + 0] = 0xFF;
    tramp[steal_len + 1] = 0x25;
    *(uint32_t *)(tramp + steal_len + 2) = 0;
    *(uint64_t *)(tramp + steal_len + 6) = (uint64_t)((uint8_t *)real_fn + steal_len);
    g_tramp_off += ((steal_len + 14 + 15) & ~15);

    DWORD oldProt = 0;
    if (!VirtualProtect(real_fn, steal_len, PAGE_EXECUTE_READWRITE, &oldProt)) return NULL;
    p[0] = 0xFF;
    p[1] = 0x25;
    *(uint32_t *)(p + 2) = 0;
    *(uint64_t *)(p + 6) = (uint64_t)bridge_fn;
    for (size_t i = 14; i < steal_len; i++) p[i] = 0x90;
    VirtualProtect(real_fn, steal_len, oldProt, &oldProt);
    FlushInstructionCache(GetCurrentProcess(), real_fn, steal_len);
    return tramp;
}

typedef HRESULT (WINAPI *PFN_CreateDXGIFactory)(REFIID, void **);
typedef HRESULT (WINAPI *PFN_CreateDXGIFactory1)(REFIID, void **);
typedef HRESULT (WINAPI *PFN_CreateDXGIFactory2)(UINT, REFIID, void **);
typedef HRESULT (WINAPI *PFN_D3D12CreateDevice)(void *, UINT, REFIID, void **);
typedef HRESULT (WINAPI *PFN_D3D12GetInterface)(REFCLSID, REFIID, void **);
typedef HRESULT (WINAPI *PFN_D3D12GetDebugInterface)(REFIID, void **);

static PFN_CreateDXGIFactory      g_rdoc_CreateDXGIFactory = NULL,      g_tramp_CreateDXGIFactory = NULL;
static PFN_CreateDXGIFactory1     g_rdoc_CreateDXGIFactory1 = NULL,     g_tramp_CreateDXGIFactory1 = NULL;
static PFN_CreateDXGIFactory2     g_rdoc_CreateDXGIFactory2 = NULL,     g_tramp_CreateDXGIFactory2 = NULL;
static PFN_D3D12CreateDevice      g_rdoc_D3D12CreateDevice = NULL,      g_tramp_D3D12CreateDevice = NULL;
static PFN_D3D12GetInterface      g_rdoc_D3D12GetInterface = NULL,      g_tramp_D3D12GetInterface = NULL;
static PFN_D3D12GetDebugInterface g_rdoc_D3D12GetDebugInterface = NULL, g_tramp_D3D12GetDebugInterface = NULL;

static HMODULE g_hooked_dxgi_base = NULL;
static HMODULE g_hooked_d3d12_base = NULL;
static DWORD g_tls_idx = TLS_OUT_OF_INDEXES;

static int tls_get_depth(void) {
    if (g_tls_idx == TLS_OUT_OF_INDEXES) return 0;
    return (int)(intptr_t)TlsGetValue(g_tls_idx);
}
static void tls_set_depth(int v) {
    if (g_tls_idx != TLS_OUT_OF_INDEXES) TlsSetValue(g_tls_idx, (LPVOID)(intptr_t)v);
}

static int should_route_to_renderdoc(void *retaddr, char *modNameOut, size_t modNameCap) {
    modNameOut[0] = '\0';
    HMODULE mod = NULL;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCSTR)retaddr, &mod) || !mod) {
        strncpy(modNameOut, "<dynamic>", modNameCap - 1);
        return 1; // Dynamically allocated / unpacked game code
    }
    char full[MAX_PATH] = {0};
    GetModuleFileNameA(mod, full, MAX_PATH);
    const char *base = strrchr(full, '\\');
    base = base ? (base + 1) : full;
    strncpy(modNameOut, base, modNameCap - 1);
    modNameOut[modNameCap - 1] = '\0';
    // ONLY route calls from the main game executable (re4.exe) to RenderDoc.
    // All other DLLs (renderdoc.dll, D3D12Core.dll, dinput8.dll, etc.) go straight to tramp.
    HMODULE hMain = GetModuleHandleA(NULL);
    return (mod == hMain) ? 1 : 0;
}

static void hook_d3d12(HMODULE hD3D12);

static HRESULT WINAPI Bridge_CreateDXGIFactory(REFIID riid, void **ppFactory) {
    char caller[64];
    if (!should_route_to_renderdoc(__builtin_return_address(0), caller, sizeof(caller))) {
        return g_tramp_CreateDXGIFactory(riid, ppFactory);
    }
    HMODULE h12 = GetModuleHandleW(L"d3d12.dll");
    if (h12 && h12 != g_hooked_d3d12_base) hook_d3d12(h12);
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_CreateDXGIFactory) {
        log_msg("CALL CreateDXGIFactory from %s -> RenderDoc", caller);
        tls_set_depth(1);
        HRESULT hr = g_rdoc_CreateDXGIFactory(riid, ppFactory);
        tls_set_depth(0);
        return hr;
    }
    return g_tramp_CreateDXGIFactory(riid, ppFactory);
}

static HRESULT WINAPI Bridge_CreateDXGIFactory1(REFIID riid, void **ppFactory) {
    char caller[64];
    if (!should_route_to_renderdoc(__builtin_return_address(0), caller, sizeof(caller))) {
        return g_tramp_CreateDXGIFactory1(riid, ppFactory);
    }
    HMODULE h12 = GetModuleHandleW(L"d3d12.dll");
    if (h12 && h12 != g_hooked_d3d12_base) hook_d3d12(h12);
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_CreateDXGIFactory1) {
        log_msg("CALL CreateDXGIFactory1 from %s -> RenderDoc", caller);
        tls_set_depth(1);
        HRESULT hr = g_rdoc_CreateDXGIFactory1(riid, ppFactory);
        tls_set_depth(0);
        return hr;
    }
    return g_tramp_CreateDXGIFactory1(riid, ppFactory);
}

static HRESULT WINAPI Bridge_CreateDXGIFactory2(UINT flags, REFIID riid, void **ppFactory) {
    char caller[64];
    if (!should_route_to_renderdoc(__builtin_return_address(0), caller, sizeof(caller))) {
        return g_tramp_CreateDXGIFactory2(flags, riid, ppFactory);
    }
    HMODULE h12 = GetModuleHandleW(L"d3d12.dll");
    if (h12 && h12 != g_hooked_d3d12_base) hook_d3d12(h12);
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_CreateDXGIFactory2) {
        log_msg("CALL CreateDXGIFactory2(flags=0x%X) from %s -> RenderDoc", flags, caller);
        tls_set_depth(1);
        HRESULT hr = g_rdoc_CreateDXGIFactory2(flags, riid, ppFactory);
        tls_set_depth(0);
        return hr;
    }
    return g_tramp_CreateDXGIFactory2(flags, riid, ppFactory);
}

static HRESULT WINAPI Bridge_D3D12CreateDevice(void *pAdapter, UINT minFL, REFIID riid, void **ppDevice) {
    char caller[64];
    if (!should_route_to_renderdoc(__builtin_return_address(0), caller, sizeof(caller))) {
        return g_tramp_D3D12CreateDevice(pAdapter, minFL, riid, ppDevice);
    }
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_D3D12CreateDevice) {
        log_msg("CALL D3D12CreateDevice(adapter=%p, fl=0x%X) from %s -> RenderDoc", pAdapter, minFL, caller);
        tls_set_depth(1);
        HRESULT hr = g_rdoc_D3D12CreateDevice(pAdapter, minFL, riid, ppDevice);
        tls_set_depth(0);
        log_msg("  D3D12CreateDevice hr=0x%08lX", (unsigned long)hr);
        return hr;
    }
    return g_tramp_D3D12CreateDevice(pAdapter, minFL, riid, ppDevice);
}

static HRESULT WINAPI Bridge_D3D12GetInterface(REFCLSID rclsid, REFIID riid, void **ppvDebug) {
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_D3D12GetInterface) {
        log_msg("CALL D3D12GetInterface -> RenderDoc");
        tls_set_depth(1);
        HRESULT hr = g_rdoc_D3D12GetInterface(rclsid, riid, ppvDebug);
        tls_set_depth(0);
        return hr;
    }
    return g_tramp_D3D12GetInterface(rclsid, riid, ppvDebug);
}

static HRESULT WINAPI Bridge_D3D12GetDebugInterface(REFIID riid, void **ppvDebug) {
    int d = tls_get_depth();
    if (d == 0 && g_rdoc_D3D12GetDebugInterface) {
        tls_set_depth(1);
        HRESULT hr = g_rdoc_D3D12GetDebugInterface(riid, ppvDebug);
        tls_set_depth(0);
        return hr;
    }
    return g_tramp_D3D12GetDebugInterface(riid, ppvDebug);
}

static void hook_one(HMODULE mod, const char *name, void *bridge, size_t steal_len, void **out_rdoc, void **out_tramp) {
    void *real_fn = get_real_export(mod, name);
    void *hook_fn = (void *)GetProcAddress(mod, name);
    log_msg("Hook %s (mod=%p): real=%p, rdoc=%p", name, mod, real_fn, hook_fn);
    if (!real_fn || !hook_fn || real_fn == hook_fn) {
        log_msg("  SKIP %s", name);
        return;
    }
    void *tramp = install_detour(real_fn, bridge, steal_len);
    if (tramp) {
        *out_rdoc = hook_fn;
        *out_tramp = tramp;
        log_msg("  OK %s -> tramp=%p", name, tramp);
    }
}

static void hook_dxgi(HMODULE hDxgi) {
    if (!hDxgi) return;
    EnterCriticalSection(&g_lock);
    if (hDxgi != g_hooked_dxgi_base) {
        g_tramp_CreateDXGIFactory = NULL;
        g_tramp_CreateDXGIFactory1 = NULL;
        g_tramp_CreateDXGIFactory2 = NULL;
        hook_one(hDxgi, "CreateDXGIFactory",  (void *)Bridge_CreateDXGIFactory,  16, (void **)&g_rdoc_CreateDXGIFactory,  (void **)&g_tramp_CreateDXGIFactory);
        hook_one(hDxgi, "CreateDXGIFactory1", (void *)Bridge_CreateDXGIFactory1, 15, (void **)&g_rdoc_CreateDXGIFactory1, (void **)&g_tramp_CreateDXGIFactory1);
        hook_one(hDxgi, "CreateDXGIFactory2", (void *)Bridge_CreateDXGIFactory2, 15, (void **)&g_rdoc_CreateDXGIFactory2, (void **)&g_tramp_CreateDXGIFactory2);
        if (g_tramp_CreateDXGIFactory2) g_hooked_dxgi_base = hDxgi;
    }
    LeaveCriticalSection(&g_lock);
}

static void hook_d3d12(HMODULE hD3D12) {
    if (!hD3D12) return;
    EnterCriticalSection(&g_lock);
    if (hD3D12 != g_hooked_d3d12_base) {
        g_tramp_D3D12CreateDevice = NULL;
        g_tramp_D3D12GetInterface = NULL;
        g_tramp_D3D12GetDebugInterface = NULL;
        hook_one(hD3D12, "D3D12CreateDevice",      (void *)Bridge_D3D12CreateDevice,      15, (void **)&g_rdoc_D3D12CreateDevice,      (void **)&g_tramp_D3D12CreateDevice);
        hook_one(hD3D12, "D3D12GetInterface",      (void *)Bridge_D3D12GetInterface,      15, (void **)&g_rdoc_D3D12GetInterface,      (void **)&g_tramp_D3D12GetInterface);
        hook_one(hD3D12, "D3D12GetDebugInterface", (void *)Bridge_D3D12GetDebugInterface, 16, (void **)&g_rdoc_D3D12GetDebugInterface, (void **)&g_tramp_D3D12GetDebugInterface);
        if (g_tramp_D3D12CreateDevice) g_hooked_d3d12_base = hD3D12;
    }
    LeaveCriticalSection(&g_lock);
}

// ntdll LdrRegisterDllNotification structures
typedef struct _UNICODE_STRING_MIN {
    USHORT Length;
    USHORT MaximumLength;
    PWSTR  Buffer;
} UNICODE_STRING_MIN;

typedef struct _LDR_DLL_LOADED_NOTIFICATION_DATA {
    ULONG Flags;
    const UNICODE_STRING_MIN *FullDllName;
    const UNICODE_STRING_MIN *BaseDllName;
    PVOID DllBase;
    ULONG SizeOfImage;
} LDR_DLL_LOADED_NOTIFICATION_DATA;

typedef union _LDR_DLL_NOTIFICATION_DATA {
    LDR_DLL_LOADED_NOTIFICATION_DATA Loaded;
    LDR_DLL_LOADED_NOTIFICATION_DATA Unloaded;
} LDR_DLL_NOTIFICATION_DATA;

typedef VOID (CALLBACK *PLDR_DLL_NOTIFICATION_FUNCTION)(ULONG, const LDR_DLL_NOTIFICATION_DATA *, PVOID);
typedef LONG (NTAPI *PFN_LdrRegisterDllNotification)(ULONG, PLDR_DLL_NOTIFICATION_FUNCTION, PVOID, PVOID *);

static VOID CALLBACK on_dll_notify(ULONG reason, const LDR_DLL_NOTIFICATION_DATA *data, PVOID ctx) {
    (void)ctx;
    if (reason != 1 || !data || !data->Loaded.BaseDllName || !data->Loaded.BaseDllName->Buffer) return;
    const wchar_t *base = data->Loaded.BaseDllName->Buffer;
    if (_wcsicmp(base, L"d3d12.dll") == 0) {
        log_msg("LdrNotify LOADED d3d12.dll @ %p", data->Loaded.DllBase);
        hook_d3d12((HMODULE)data->Loaded.DllBase);
    } else if (_wcsicmp(base, L"dxgi.dll") == 0) {
        log_msg("LdrNotify LOADED dxgi.dll @ %p", data->Loaded.DllBase);
        hook_dxgi((HMODULE)data->Loaded.DllBase);
    }
}

static DWORD WINAPI init_thread(LPVOID param) {
    (void)param;
    log_msg("init_thread started");
    HMODULE hDxgi = LoadLibraryW(L"dxgi.dll");
    if (hDxgi) hook_dxgi(hDxgi);
    HMODULE h12 = GetModuleHandleW(L"d3d12.dll");
    if (h12) hook_d3d12(h12);
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE hinst, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hinst);
        if (!GetModuleHandleA("renderdoc.dll")) {
            return TRUE; // RenderDoc not loaded; stay completely inert!
        }
        InitializeCriticalSection(&g_lock);
        g_tls_idx = TlsAlloc();
        log_msg("DllMain ATTACH: renderdoc.dll detected!");

        HMODULE hNtdll = GetModuleHandleW(L"ntdll.dll");
        if (hNtdll) {
            PFN_LdrRegisterDllNotification reg = (PFN_LdrRegisterDllNotification)GetProcAddress(hNtdll, "LdrRegisterDllNotification");
            if (reg) {
                PVOID cookie = NULL;
                LONG st = reg(0, on_dll_notify, NULL, &cookie);
                log_msg("LdrRegisterDllNotification status=0x%08lX", (unsigned long)st);
            }
        }

        HANDLE hThread = CreateThread(NULL, 0, init_thread, NULL, 0, NULL);
        if (hThread) CloseHandle(hThread);
    }
    return TRUE;
}
