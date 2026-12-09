#include <Windows.h>

typedef HRESULT (WINAPI *CreateDeviceFn)(IUnknown *, UINT, REFIID, void **);
typedef HRESULT (WINAPI *GetInterfaceFn)(REFCLSID, REFIID, void **);
static INIT_ONCE g_once = INIT_ONCE_STATIC_INIT;
static HMODULE g_original = nullptr;
static HMODULE g_renderdoc = nullptr;
static CreateDeviceFn g_create_device = nullptr;
static GetInterfaceFn g_get_interface = nullptr;

static BOOL CALLBACK Initialize(PINIT_ONCE, PVOID, PVOID *) {
    g_original = LoadLibraryW(L"d3d12_original.dll");
    g_renderdoc = LoadLibraryW(L"C:\\Users\\admin\\Desktop\\RenderDoc_1.43_64_RE_patched\\RenderDoc_1.43_64_RE_patched\\renderdoc.dll");
    if (g_original) {
        g_create_device = reinterpret_cast<CreateDeviceFn>(GetProcAddress(g_original, "D3D12CreateDevice"));
        g_get_interface = reinterpret_cast<GetInterfaceFn>(GetProcAddress(g_original, "D3D12GetInterface"));
    }
    return TRUE;
}

static void InitializeOnce() {
    InitOnceExecuteOnce(&g_once, Initialize, nullptr, nullptr);
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) DisableThreadLibraryCalls(instance);
    return TRUE;
}

extern "C" HRESULT WINAPI D3D12CreateDevice(IUnknown *adapter, UINT minimumFeatureLevel, REFIID riid, void **device) {
    InitializeOnce();
    return g_create_device ? g_create_device(adapter, minimumFeatureLevel, riid, device) : E_FAIL;
}

extern "C" HRESULT WINAPI D3D12GetInterface(REFCLSID clsid, REFIID riid, void **object) {
    InitializeOnce();
    return g_get_interface ? g_get_interface(clsid, riid, object) : E_FAIL;
}
