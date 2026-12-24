# arranque común: dos copias en el menú principal. Uso: exec(open(pre).read()) con OUTD definido y N=(1,2)
import sys,os,time,struct,shutil
B=r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"
_s=open(B+r"\mptest.py",encoding="utf-8").read(); _a=sys.argv; sys.argv=["x",OUTD,"0","0"]
exec(_s[:_s.index("a=C(1);")]); sys.argv=_a
PH.append("KEEP")
# SIEMPRE oculto y mudo (una prueba asustó al usuario a todo volumen): escritorio oculto y ajustes de contra_pc.py, que se reponen al salir
if os.environ.get("RBU_PRUEBA") != "1":
    import ctypes, atexit
    os.environ["RBU_PRUEBA"] = "1"; sys.path.insert(0, B)
    import contra_pc as Q
    _abiertos = []
    def _fin():
        for p in _abiertos:
            try: p.kill()
            except Exception: pass
        time.sleep(1.5); Q.restaura()
    atexit.register(_fin); Q.prepara()
    _d = Q.u.CreateDesktopW("rbu_rival", None, None, 0, 0x10000000, None); Q.u.SetThreadDesktop.argtypes = [ctypes.c_void_p]; Q.u.SetThreadDesktop(_d)
    def launch(*x, **y): p = Q.Oculto(*x, **y); _abiertos.append(p); return p
RES=[]
def check(ok,what): RES.append(bool(ok)); log(("BIEN  " if ok else "FALLO ")+what); return ok
def ok_(a): return 0x08800000<=a<0x0C000000
def stack(c):
    d=c.d; ui=d.u32(0x08B89444); st=d.u32(ui+0x1E0); n=d.u32(st+0x88)
    return [(d.u32(st+0x44+4*i),d.read(d.u32(st+0x44+4*i)+0x10,24).split(b"\0")[0].decode("latin1")) for i in range(1,min(n,16)+1)]
def top(c): s=stack(c); return s[-1][1] if s else ""
def sel(c):
    m=stack(c)[-1][0]
    for i in range(4):
        w=c.d.u32(m+0x168+4*i)
        if ok_(w): return c.d.u32(w+0xC)*c.d.u32(w+8)+c.d.u32(w+0x10)
    return -1
def btn(c,b,v): c.d.call("input.buttons.send",buttons={b:v})
def arranca(N):
    cs=[]
    for n in N: cs.append(C(n)); time.sleep(2)
    for c in cs: c.conn()
    time.sleep(8)
    for c in cs: c.press("cross")
    time.sleep(10)
    for c in cs: c.find()
    for k in range(25):
        ts=[c.st()["top"] for c in cs]
        if all(t=="MainMenu" for t in ts): break
        for c,t in zip(cs,ts):
            if t!="MainMenu": c.press("cross")
        time.sleep(2.5)
    time.sleep(1.5); return cs
def cierra(cs):
    for c in cs:
        try: c.p.kill()
        except Exception: pass
def logs(n,pat=("menu:","mp:")):
    L=open(B+rf"\p{n}\memstick\PSP\PLUGINS\rbmulti\log.txt",encoding="utf-8",errors="replace").read().splitlines()
    return "\n".join(l for l in L if any(x in l for x in pat))
