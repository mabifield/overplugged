"""1.1: final animado de VERSUS (por puntos y por sobrevivir), fotos en los dos. fintest.py <salida>"""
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
if not os.path.isdir(B+r"\p2\memstick\PSP\GAME\ULES01243\MUSIC\ZFINCORTA"): log("OJO: P2 sin la canción corta")
def fotos(nom, s=9):
    e=time.time()+s; k=0
    while time.time()<e:
        for c in cs: c.shot(f"{nom}_{k:02d}")
        k+=1; time.sleep(.12)
try:
    b.cmd(4,2); time.sleep(1); a.cmd(4,1); hasta(lambda:fases()==["PICK"]*2,60,"enlazados"); a.press("cross")
    # canción entera: P2 cae con más puntos (failed = 1 de verdad); P1 sigue hasta el final
    reparto(LARGA,3)
    if not vs(a)["versus"]: a.press("rtrigger"); time.sleep(.6)
    a.cmd(23,0); time.sleep(.6); check([vs(c)["versus"] for c in cs]==[1,1],"VERSUS en los dos"); toca(); bot(a,1); bot(b,1); time.sleep(12); b.cmd(11,900000); time.sleep(1); tumba(b)
    if not hasta(lambda:fases()[1]=="END",60,"P2 fuera"): raise SystemExit("P2 no ha caído: no sigo")
    time.sleep(3); b.shot("esperando")
    r=[vs(c) for c in cs]; check(r[1]["failed"]==1 and r[0]["failed"]==0,f"ha caído P2 de verdad {r}"); check(fases()[0]=="PLAY","P1 sigue tocando")
    for _ in range(3): b.press("cross"); time.sleep(.3)
    check(fases()[1]=="END","P2 no puede salir del resumen mientras P1 toca")
    e=time.time()+420
    while time.time()<e and fases()[0]!="END": time.sleep(.4)
    fotos("palmo",8); r=[vs(c) for c in cs]; log(r); check(r[0]["own"]<r[1]["own"] and r[0]["own"]==r[1]["peer"] and r[1]["own"]==r[0]["peer"],"gana P1 con menos puntos; marcadores finales iguales en los dos")
    cierra_resumen()
    # saltar el final con × : el resumen no se cierra con esa pulsación
    reparto(CORTA,3); toca(); bot(a,1); bot(b,1); hasta(lambda:fases()==["END"]*2,90,"final"); time.sleep(1.9); a.press("cross"); time.sleep(.75); a.shot("salto"); b.shot("salto")
    check(fases()[0]=="END","× salta la animación pero deja el resumen"); cierra_resumen()
    log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs)
