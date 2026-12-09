import struct

with open(r"E:\TLOU\A9254(1)\The Last of Us\tlou-ii.exe", "rb") as f:
    data = f.read()

e_lfanew = struct.unpack_from("<I", data, 0x3c)[0]
num_sec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
opt_size = struct.unpack_from("<H", data, e_lfanew + 20)[0]
sec_off = e_lfanew + 24 + opt_size
secs = []
for i in range(num_sec):
    s = sec_off + i * 40
    vsize, va, rsize, ra = struct.unpack_from("<IIII", data, s + 8)
    secs.append((va, max(vsize, rsize), ra))

def rva_to_off(rva):
    for va, vs, ra in secs:
        if va <= rva < va + vs:
            return ra + (rva - va)
    return None

# Scan 0x128b000 .. 0x128df00 for all ASCII and UTF-16LE strings referenced via LEA
start_rva = 0x128b000
off = rva_to_off(start_rva)
chunk = data[off:off + 0x3000]
for i in range(len(chunk) - 7):
    if chunk[i:i + 3] in (b"\x48\x8d\x0d", b"\x48\x8d\x15", b"\x48\x8d\x05", b"\x4c\x8d\x05", b"\x4c\x8d\x0d", b"\x4c\x8d\x15"):
        disp = struct.unpack_from("<i", chunk, i + 3)[0]
        target_rva = start_rva + i + 7 + disp
        toff = rva_to_off(target_rva)
        if toff:
            s = data[toff:toff + 80].split(b"\0")[0]
            if len(s) >= 5 and all(32 <= b < 127 for b in s[:8]):
                print(" ", hex(start_rva + i), "->", s.decode("ascii", "ignore"))
