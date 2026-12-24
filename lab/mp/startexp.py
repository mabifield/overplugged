"""Pantalla de inicio: piezas, tiempos y memoria. startexp.py <salida>"""
import sys; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
from PIL import Image
a=C(1)
try:
    a.conn(); ult=None; e=time.time()+60; vis=None; pul=0
    while time.time()<e:
        try: s=[n for _,n in stack(a)]
        except Exception: s=None
        if s!=ult: log("pila",s); ult=s
        if s and s[-1]=="ConfirmationPopup" and time.time()-pul>4: pul=time.time(); time.sleep(1); a.press("cross")
        elif s and s[-1] not in("ConfirmationPopup","Loading","HelpBar","Popup") and "_Logo" not in s[-1] and pul:
            if vis is None: vis=time.time(); log("pantalla",s)
            d=time.time()-vis
            if d<3: a.shot(f"s{int(d*10):02d}")
            elif d>6: break
        time.sleep(.05)
    a.shot("start"); st=stack(a); log(st)
    ram=b"".join(a.d.read(0x08800000+i*0x100000,0x100000) for i in range(24)); open(OUTD+r"\ram.bin","wb").write(ram)
    U=lambda x:struct.unpack_from("<I",ram,x-0x08800000)[0]; F=lambda x:struct.unpack_from("<f",ram,x-0x08800000)[0]; ok=lambda x:0x08800000<=x<0x0A000000-0x200 and x%4==0
    nom=lambda x: ram[x-0x08800000+0x10:x-0x08800000+0x40].split(b"\0")[0].decode("latin1")
    def ver(n,p,v):
        while ok(n) and n not in v:
            v.add(n); r=U(n+0x164); t=U(r) if ok(r) else 0
            print("  "*p,f"{n:08x} vt={U(n):08x} «{nom(n)}» pos=({F(n+0x70):.1f},{F(n+0x74):.1f}) esc=({F(n+0x80):.2f},{F(n+0x84):.2f}) a={F(n+0x9c):.2f} t={t:08x}",[f"{U(t+4*i):08x}" for i in (1,3)] if ok(t) else "")
            ver(U(n+0x154),p+1,v); n=U(n+0x158)
    for m,nm in st:
        if nm!="HelpBar": print("==",nm); ver(m,0,set())
finally: cierra([a])
