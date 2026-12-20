"""Analiza spy.txt: para cada EVAL, número de guion (tabla global) y desensamblado. spy_anal.py <carpeta>"""
import sys, re, struct, pickle, os
D = sys.argv[1]
ram = open(os.path.join(D, "ram.bin"), "rb").read()
B = 0x08800000; N = len(ram) // 4
W = struct.unpack("<%dI" % N, ram[:N * 4])
H = pickle.load(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\menu\r_spy\hashes.pkl", "rb"))
def u(a): return W[(a - B) // 4]
# tabla de guiones (se busca de nuevo en esta RAM: punteros consecutivos a la zona 0x08e4..0x08f0)
base = 0x8f00cd0
tab = []
a = base
while 0x08e40000 <= u(a) < 0x08f00000: tab.append(u(a)); a += 4
idx = {p: i for i, p in enumerate(tab)}
def dis(a, maxw=40):
    out = []
    for _ in range(maxw):
        w = u(a); op = w & 0xff; ln = (w >> 8) & 0xff; arg = (w & 0xfffffff) >> 16
        if op == 0xff: out.append("  end"); break
        args = [u(a + 4 * k) for k in range(1, ln)] if ln > 0 else []
        names = ["%08x%s" % (x, "(" + H[x] + ")" if x in H else "") for x in args]
        nm = {0x16: "call f%d" % arg, 0x12: "push", 0x13: "pushf", 0x18: "pushacc", 0x19: "pop", 0x05: "jz %d" % arg,
              0x04: "jmp %d" % arg, 0x17: "sub", 0x01: "hdr ev=%d" % arg, 0x02: "lbl %d" % arg}.get(op, "op%02x a=%d" % (op, arg))
        out.append("  %08x %s %s" % (a, nm, " ".join(names)))
        a += 4 * max(ln, 1)
    return "\n".join(out)
seen = []
for l in open(os.path.join(D, "spy.txt"), encoding="utf-8"):
    if "spy:" in l: print(l.strip()); continue
    m = re.search(r"EVAL p1=(\w+) code=(\w+)", l)
    if not m: continue
    c = int(m.group(2), 16)
    key = c
    i = idx.get(c, None)
    print("EVAL", m.group(1), hex(c), "guion", i if i is not None else "?")
    if key not in seen:
        seen.append(key); print(dis(c))
