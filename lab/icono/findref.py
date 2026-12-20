"""Busca en EBOOT.elf (MIPS LE) pares lui/addiu|ori que construyen una dirección dada.
Uso: python findref.py EBOOT.elf 0x08b370d4 [0x...]"""
import struct, sys

data = open(sys.argv[1], "rb").read()
targets = [int(x, 16) for x in sys.argv[2:]]
e_phoff, = struct.unpack_from("<I", data, 0x1c)
e_phentsize, e_phnum = struct.unpack_from("<HH", data, 0x2a)
segs = []
for i in range(e_phnum):
    p_type, p_off, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align = struct.unpack_from("<8I", data, e_phoff + i * e_phentsize)
    if p_type == 1:
        segs.append((p_off, p_vaddr, p_filesz, p_flags))

for (off, va, sz, fl) in segs:
    if not (fl & 1):
        continue
    n = sz // 4
    words = struct.unpack_from("<%dI" % n, data, off)
    for i, w in enumerate(words):
        if (w >> 26) != 0x0F:   # lui
            continue
        rt = (w >> 16) & 31
        hi = w & 0xFFFF
        for j in range(i + 1, min(i + 40, n)):
            w2 = words[j]
            op = w2 >> 26
            rs = (w2 >> 21) & 31
            imm = w2 & 0xFFFF
            if rs != rt:
                continue
            if op == 0x09:      # addiu
                val = ((hi << 16) + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
            elif op == 0x0D:    # ori
                val = (hi << 16) | imm
            elif op in (0x23, 0x2B, 0x21, 0x25, 0x20, 0x24, 0x28, 0x29, 0x31, 0x39):  # loads/stores con base
                val = ((hi << 16) + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
            else:
                continue
            if val in targets:
                print("%08x -> %08x (lui @ %08x)" % (va + j * 4, val, va + i * 4))
