"""Menú principal: árbol de piezas y volcado de memoria, para encontrar el logo. logoexp.py <salida>"""
import sys; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
cs=arranca((1,)); a=cs[0]
try:
    time.sleep(2); a.shot("menu"); log(top(a),stack(a))
    ram=b"".join(a.d.read(0x08800000+i*0x100000,0x100000) for i in range(24)); open(OUTD+r"\ram.bin","wb").write(ram); log("volcado",len(ram))
    U=lambda x:struct.unpack_from("<I",ram,x-0x08800000)[0]; F=lambda x:struct.unpack_from("<f",ram,x-0x08800000)[0]; ok=lambda x:0x08800000<=x<0x0A000000-0x200 and x%4==0
    def nom(x): 
        s=ram[x-0x08800000+0x10:x-0x08800000+0x40].split(b"\0")[0]; return s.decode("latin1")
    def ver(n,p,vis):
        while ok(n) and n not in vis:
            vis.add(n); r=U(n+0x164); t=U(r) if ok(r) else 0
            print("  "*p,f"{n:08x} vt={U(n):08x} «{nom(n)}» pos=({F(n+0x70):.1f},{F(n+0x74):.1f}) a={F(n+0x9c):.2f} 164={r:08x}->{t:08x}",[f"{U(t+4*i):08x}" for i in range(6)] if ok(t) else "")
            ver(U(n+0x154),p+1,vis); n=U(n+0x158)
    for m,nm in stack(a): print("==",nm); ver(m,0,set())
finally: cierra(cs)
