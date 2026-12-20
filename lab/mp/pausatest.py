"""1.0: × mantenida al enlazar, CONTROLES en la pausa y panel de SELECT solo con la cruceta. pausatest.py <salida>"""
import sys,zlib; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
cs=arranca((1,2)); a,b=cs
fases=lambda:[c.st()["phase"] for c in cs]
def hasta(f,s,q):
    e=time.time()+s
    while time.time()<e:
        if f(): return check(True,q)
        time.sleep(.1)
    for c in cs: c.shot("fallo_"+str(len(RES)))
    return check(False,q+f" {fases()} {[top(c) for c in cs]}")
def piloto():
    for c in cs: c.w(0x08b7d808,c.d.u32(0x08b7d808)|1|0x2000)
def cancion():
    hasta(lambda:top(a) in("QuickPlaySelect","Difficulty"),30,"lista"); time.sleep(3)
    if top(a)=="QuickPlaySelect": a.press("cross"); hasta(lambda:top(a)=="Difficulty",15,"dificultad"); time.sleep(1)
    a.press("cross"); hasta(lambda:fases()==["SETUP"]*2,10,"reparto"); time.sleep(3)
    a.press("start"); time.sleep(.5); a.press("cross")
    hasta(lambda:fases()==["PLAY"]*2,90,"en marcha"); piloto(); time.sleep(4)
tk=lambda c:(c.game() or {}).get("tick",0)
def deriva(q,n=14):            # desfase en los segundos siguientes a reanudar
    o=[]
    for _ in range(n): time.sleep(.5); o.append(a.st()["off"])
    log("desfase",q,o); return o
def a_controles(c):           # desde la pausa, cursor en REANUDAR
    c.press("down"); time.sleep(.2); btn(c,"cross",True); time.sleep(2.5)
    check(top(c)=="Controls",f"P{c.n} × mantenida en CONTROLES abre la pantalla y no la confirma: "+top(c)); btn(c,"cross",False); time.sleep(.4)
try:
    # 1) × mantenida desde CREAR PARTIDA hasta después del enlace
    b.cmd(4,2); time.sleep(6)
    a.press("up"); time.sleep(1); a.press("cross"); time.sleep(2.5); btn(a,"cross",True); visto=set(); e=time.time()+16
    while time.time()<e and top(a)!="QuickPlaySelect": visto.add(top(a)); time.sleep(.03)
    btn(a,"cross",False); check("Controls" not in visto,f"CREAR PARTIDA con × mantenida no abre Controles {sorted(visto)}")
    a.cmd(12,zlib.crc32(b"ZROSEPRECISA")); cancion()
    # 2) panel de SELECT
    n0=logs(1).count("intercambio"); a.press("select"); time.sleep(.2); a.shot("panel"); a.press("circle"); time.sleep(.3)
    check(logs(1).count("intercambio")==n0,"SELECT + ○ ya no hace nada")
    time.sleep(3.2); a.press("select"); a.press("right"); time.sleep(.5); a.shot("panel_der"); b.shot("propuesta")
    log("\n".join(logs(1).splitlines()[-3:]))
    # 3) controles en la pausa del anfitrión (antes, una pausa normal de referencia)
    time.sleep(1); a.press("start"); hasta(lambda:fases()==["PAUSE"]*2 and top(a)==top(b)=="PauseMenu",8,"pausa normal"); time.sleep(.6)
    b.press("cross"); hasta(lambda:fases()==["PLAY"]*2,15,"reanudan"); ref=deriva("pausa normal")
    a.press("start"); hasta(lambda:fases()==["PAUSE"]*2 and top(a)==top(b)=="PauseMenu",8,"pausa en los dos"); time.sleep(.5); a.shot("pausa")
    a_controles(a); a.shot("controles"); b.shot("espera")
    t=tk(b); b.press("cross"); time.sleep(2); check(fases()==["PAUSE"]*2 and tk(b)==t,"P2 no puede reanudar mientras P1 está en CONTROLES")
    a.press("right"); time.sleep(.6); a.shot("controles2"); a.press("left"); time.sleep(.6); a.press("cross"); time.sleep(1.5)
    check(top(a)=="PauseMenu" and fases()==["PAUSE"]*2,"P1 sale de CONTROLES a nuestra pausa: "+top(a)); a.shot("vuelta")
    b.press("cross"); hasta(lambda:fases()==["PLAY"]*2,15,"P2 reanuda y siguen los dos"); ctl=deriva("tras CONTROLES")
    check(max(map(abs,ctl[-4:]))<=max(100,max(map(abs,ref[-4:]))),"sincronizados tras CONTROLES igual que tras una pausa normal")
    # 4) a la vez: P1 entra en CONTROLES y P2 reanuda, con distintos desfases
    for i,dt in enumerate((0,.06,.15,.4)):
        b.press("start"); hasta(lambda:fases()==["PAUSE"]*2 and top(a)==top(b)=="PauseMenu",8,f"pausa {i}"); time.sleep(.6)
        a.press("down"); time.sleep(.2)
        btn(a,"cross",True); time.sleep(dt); btn(b,"cross",True); time.sleep(.1); btn(a,"cross",False); btn(b,"cross",False); time.sleep(4)
        f=fases(); log("a la vez",dt,f,top(a),top(b))
        check(f in(["PAUSE"]*2,["PLAY"]*2),f"desfase {dt}: los dos igual {f}")
        if f[0]=="PAUSE":
            if top(a)=="Controls": a.press("circle"); time.sleep(1.5)
            b.press("cross")
        hasta(lambda:fases()==["PLAY"]*2,15,"siguen"); time.sleep(2)
    # 5) invitado en CONTROLES y el anfitrión abandona
    b.press("start"); hasta(lambda:fases()==["PAUSE"]*2 and top(a)==top(b)=="PauseMenu",8,"pausa de P2"); time.sleep(.6); a_controles(b)
    a.press("up"); time.sleep(.3); a.shot("abandonar"); a.press("cross")
    hasta(lambda:fases()==["PICK"]*2,40,"abandonar saca también al que estaba en CONTROLES")
    # 6) se va el compañero estando en CONTROLES
    cancion(); a.press("start"); hasta(lambda:top(a)=="PauseMenu",8,"pausa"); time.sleep(.6); a_controles(a)
    b.p.kill(); hasta(lambda:a.st()["phase"]=="OFF",12,"se pierde la conexión"); time.sleep(1); check(top(a)=="Controls","P1 sigue en CONTROLES: "+top(a))
    a.press("circle"); time.sleep(1.5); check(top(a)=="PauseMenu","○ vuelve a la pausa del juego: "+top(a)); a.shot("solo")
    a.press("circle"); time.sleep(2); t=tk(a); time.sleep(1); check(top(a)=="HUD" and tk(a)>t,"y la canción sigue en solitario")
    log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs); log("P1\n"+logs(1)[-1500:]); log("P2\n"+logs(2)[-900:])
