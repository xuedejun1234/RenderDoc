import struct

path = r"C:\Users\admin\AppData\Local\CrashDumps\tlou-ii.exe.57792.dmp"
with open(path, "rb") as f:
    data = f.read()

sig, ver, num_streams, dir_rva = struct.unpack_from("<4sIII", data, 0)
mods = []
crash_tid = 0
for i in range(num_streams):
    stype, dsize, rva = struct.unpack_from("<III", data, dir_rva + i * 12)
    if stype == 6:
        crash_tid = struct.unpack_from("<I", data, rva)[0]
    elif stype == 4:
        cnt = struct.unpack_from("<I", data, rva)[0]
        off = rva + 4
        for m in range(cnt):
            b, sz, _, _, nrva = struct.unpack_from("<QIIII", data, off)
            nlen = struct.unpack_from("<I", data, nrva)[0]
            mname = data[nrva + 4:nrva + 4 + nlen].decode("utf-16-le", "ignore")
            mods.append((b, b + sz, mname.split("\\")[-1]))
            off += 108

for i in range(num_streams):
    stype, dsize, rva = struct.unpack_from("<III", data, dir_rva + i * 12)
    if stype == 3:
        cnt = struct.unpack_from("<I", data, rva)[0]
        off = rva + 4
        for t in range(cnt):
            tid = struct.unpack_from("<I", data, off)[0]
            s_addr, s_sz, s_rva = struct.unpack_from("<QII", data, off + 24)
            if tid == crash_tid:
                mem = data[s_rva:s_rva + s_sz]
                for k in range(0, len(mem) - 8, 8):
                    val = struct.unpack_from("<Q", mem, k)[0]
                    for b, e, mname in mods:
                        if b <= val < e:
                            print(f"stack+{hex(k)}: {mname} + {hex(val - b)}")
            off += 48
