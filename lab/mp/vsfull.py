"""1.1: VERSUS con caos y canción entera (estrellas, caer con más puntos = perder). vsfull.py <salida>"""
import sys,zlib,shutil; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
CORTA=zlib.crc32(b"ZFINCORTA"); LARGA=zlib.crc32(b"ZROSEPRECISA")
cs=arranca((1,2)); a,b=cs
fases=lambda:[c.st()["phase"] for c in cs]
def vs(c): return dict(zip(("versus","own","peer","failed","php"),struct.unpack("<5I",c.d.read(c.base+204,20))))
def hasta(f,s,q):
    e=time.time()+s
    while time.time()<e:
        if f(): return check(True,q)
        time.sleep(.1)
    for c in cs: c.shot("fallo_"+str(len(RES)))
    return check(False,q+f" {fases()} {[top(c) for c in cs]}")
def bot(c,on):
    v=c.d.u32(0x08b7d808); c.w(0x08b7d808,v|1 if on else v&~1)
def reparto(song,exp=0):
    a.cmd(12,song)
    hasta(lambda:top(a) in("QuickPlaySelect","Difficulty"),40,"lista"); time.sleep(3)
    if top(a)=="QuickPlaySelect": a.press("cross"); hasta(lambda:top(a)=="Difficulty",15,"dificultad"); time.sleep(1)
    for _ in range(exp): a.press("down"); time.sleep(.3)
    a.press("cross"); hasta(lambda:fases()==["SETUP"]*2,10,"reparto"); time.sleep(2.5)
def toca():
    a.press("start"); time.sleep(.5); a.press("cross"); hasta(lambda:fases()==["PLAY"]*2,90,"en marcha")
def fila(q):
    r=[]
    for c in cs:
        g=c.game() or {}; s=c.st(); r.append((s["phase"],s["mult"]/100,g.get("score"),vs(c)["own"],vs(c)["peer"],g.get("en")))
    log(q,r); return r
def cierra_resumen():
    e=time.time()+60
    while time.time()<e and fases()!=["PICK"]*2:
        for c in cs:
            if c.st()["phase"]=="END": c.press("cross")
        time.sleep(1.5)
    check(fases()==["PICK"]*2,"los dos vuelven a la lista")
def abandona():
    a.press("start"); hasta(lambda:fases()==["PAUSE"]*2 and top(a)==top(b)=="PauseMenu",8,"pausa en los dos"); time.sleep(.6); a.press("up"); time.sleep(.3); a.press("cross"); hasta(lambda:fases()==["PICK"]*2,40,"abandonan los dos")
def falla_b(s=10):        # P2 deja de tocar: mínimos de combo de cada uno
    bot(b,0); ma=mb=9
    for k in range(s*4): time.sleep(.25); ma=min(ma,a.st()["mult"]/100); mb=min(mb,b.st()["mult"]/100)
    return ma,mb
def tumba(c):          # deja de tocar con sus pistas casi sin energía: cae fallando notas de verdad
    bot(c,0); bajo=struct.unpack("<I",struct.pack("<f",.03))[0]; g=c.d.u32(0x08b7d828); m=c.st()["my"]
    for i in range(4):
        if m>>i&1: c.w(g+0xd0+i*0x130,bajo)
try:
    b.cmd(4,2); time.sleep(1); a.cmd(4,1); hasta(lambda:fases()==["PICK"]*2,60,"enlazados"); a.press("cross")
    # caos en VERSUS: efecto tras efecto
    reparto(LARGA,3); a.press("rtrigger"); a.cmd(17,3); time.sleep(1); toca(); bot(a,1); bot(b,1)
    for t,n in ((13,"nieve"),(3,"x5"),(9,"bomba"),(10,"intercambio"),(22,"relevo"),(19,"dados")):
        a.cmd(18,t,3 if t not in(9,22) else 1,4000); time.sleep(8.5); r=fila("caos "+n)
        check(all(x[0]=="PLAY" and abs(x[2]-x[3])<=.1*max(x[2],20000) for x in r),"caos en VERSUS: "+n)
    check([c.st()["my"] for c in cs]==[12,3],"cada uno con sus pistas tras el intercambio"); a.cmd(17,0); abandona()
    # canción entera: P2 cae con más puntos; P1 perfecto hasta el final
    reparto(LARGA,3); a.cmd(23,0); time.sleep(.6); toca(); bot(a,1); bot(b,1)
    so=a.d.u32(0x08b7d824); tg=[a.d.u32(so+0x30C+4*i) for i in range(6)]; log("umbrales",tg)
    time.sleep(20); b.cmd(11,5000000); time.sleep(1); tumba(b); hasta(lambda:b.st()["phase"]=="END",60,"P2 cae con más puntos")
    ra=[]; e=time.time()+260; k=0
    while time.time()<e and a.st()["phase"]=="PLAY":
        g=a.d.u32(0x08b7d828); ra.append(a.d.u32(g+0x6BC) if ok_(g) else 0); k+=1
        if k%100==0: fila("sigue")
        time.sleep(.3)
    check(top(a) in("Success","PostSuccess"),"P1 completa la canción: "+top(a)); log("racha muestreada",max(x for x in ra if x<100000),"valores raros",sum(x>=100000 for x in ra))
    p=vs(a)["own"]; log("P1 perfecto:",p,"estrellas",sum(p>=x for x in tg[:5]),"doradas",p>=tg[5]); time.sleep(6); [c.shot("res") for c in cs]; cierra_resumen()
    check("mvp 1-0" in logs(1),"gana P1 aunque P2 tuviera más puntos"); log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs); log("P1\n"+logs(1,("mp:","caos:","WD"))[-2500:]); log("P2\n"+logs(2,("mp:","WD"))[-1500:])
