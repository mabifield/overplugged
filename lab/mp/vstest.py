"""1.1: VERSUS y COOP, tres canciones en la misma sesión. vstest.py <salida>"""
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
    if len(sys.argv)<3:
        # 1) VERSUS sin fallo, canción larga en Experto
        reparto(LARGA,3); a.press("rtrigger"); time.sleep(1); check([vs(c)["versus"] for c in cs]==[1,1],"VERSUS en los dos"); b.shot("rep_vs")
        toca(); bot(a,1); bot(b,1); time.sleep(30); r=fila("V1 bots"); check(all(x[2]==x[3]>0 for x in r),"cada HUD enseña solo lo suyo"); check(r[0][1]>=4 and r[1][1]>=4,"los dos con combo")
        [c.shot("jugando") for c in cs]; m=falla_b(); fila("V1 P2 falla"); check(m[1]==1,f"P2 pierde su combo (mín ×{m[1]})"); check(m[0]>=4,f"P1 conserva el suyo (mín ×{m[0]})")
        a.press("select"); b.press("select"); time.sleep(.3); [c.shot("marcador") for c in cs]; time.sleep(1)
        n=logs(1).count("intercambio"); a.press("select") if 0 else None; a.press("right"); time.sleep(.5); check(logs(1).count("intercambio")==n,"la cruceta no abre ayudas en VERSUS")
        abandona()
    # 2) VERSUS con caída: P2 no toca
    reparto(LARGA,0); a.press('rtrigger'); a.cmd(23,0); time.sleep(1); a.shot("rep_caida"); toca(); bot(a,1); bot(b,0); t=time.time()
    while time.time()-t<110 and b.st()["phase"]=="PLAY": time.sleep(.5)
    fila("V2 caída"); check(b.st()["phase"]=="END" and top(b)=="Failed_QP",f"P2 cae solo a los {time.time()-t:.0f} s: "+top(b))
    check(a.st()["phase"]=="PLAY" and top(a)=="HUD","P1 sigue tocando"); a.shot("ko"); time.sleep(3)
    b.shot("espera"); b.press("cross"); time.sleep(1); check(b.st()["phase"]=="END" and top(b)=="Failed_QP","P2 no sale del resumen mientras P1 toca")
    a.press("start"); hasta(lambda:a.st()["phase"]=="PAUSE" and top(a)=="PauseMenu",6,"P1 pausa solo"); time.sleep(1); t=time.time(); a.press("cross")
    hasta(lambda:a.st()["phase"]=="PLAY",15,"P1 reanuda"); check(time.time()-t<4,f"sin esperas de más ({time.time()-t:.1f} s)"); bot(a,1)
    time.sleep(15); r=fila("V2 P1 solo"); check(r[0][0]=="PLAY" and r[0][1]>=4,"P1 sigue bien 15 s después"); tumba(a)
    hasta(lambda:a.st()["phase"]=="END",60,"P1 cae también"); time.sleep(5); [c.shot("res_dos_caidos") for c in cs]; cierra_resumen()
    # 3) VERSUS, canción corta: P2 cae y P1 la completa
    reparto(CORTA); toca(); bot(a,1); bot(b,1); time.sleep(12); tumba(b); hasta(lambda:b.st()["phase"]=="END",25,"P2 cae")
    hasta(lambda:a.st()["phase"]=="END",60,"P1 acaba"); check(top(a) in("Success","PostSuccess"),"P1 completa la canción: "+top(a)); time.sleep(5); [c.shot("res_ko") for c in cs]; fila("V3 final"); cierra_resumen()
    # 4) COOP después de los VERSUS
    reparto(LARGA,3); a.press("ltrigger"); a.cmd(23,1); time.sleep(.6); check([vs(c)["versus"] for c in cs]==[0,0],"COOP otra vez"); toca(); bot(a,1); bot(b,1); time.sleep(5)
    check(fases()==["PLAY"]*2,"sin pausas fantasma de la canción anterior"); time.sleep(25); r=fila("C bots")
    check(all(abs(x[2]-x[3]-x[4])<=.05*x[2] for x in r),"el HUD enseña la suma"); m=falla_b(); check(m[0]==1,f"si P2 falla, P1 también pierde el combo (mín ×{m[0]})"); bot(b,1)
    a.cmd(10,5); b.cmd(10,5); [c.w(c.base+12,100) for c in cs]; [c.w(c.base+8,9) for c in cs]; time.sleep(1.2); check("doble extasis" in logs(1),"doble éxtasis ×20"); [c.shot("doble") for c in cs]; abandona()
    # 5) COOP, canción corta: resumen
    reparto(CORTA); toca(); bot(a,1); bot(b,1); time.sleep(14); a.cmd(11,31000); b.cmd(11,18500)
    hasta(lambda:fases()==["END"]*2,60,"final"); time.sleep(7); [c.shot("res_coop") for c in cs]; fila("C final")
    v=[vs(c) for c in cs]; check(v[0]["own"]==v[1]["peer"] and v[0]["peer"]==v[1]["own"],"los dos ven el mismo reparto"); cierra_resumen()
    log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs); log("P1\n"+logs(1)[-2500:]); log("P2\n"+logs(2)[-2500:])
    time.sleep(1); shutil.rmtree(B+r"\p2\memstick\PSP\GAME\ULES01243\MUSIC\ZFINCORTA",ignore_errors=True)
