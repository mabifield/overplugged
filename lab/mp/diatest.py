"""1.1: estrellas de diamante nativas (solo COOP, doradas + 5 %). diatest.py <salida>"""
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
def nodos(c):          # las 5 estrellas de UNA pasada y sin prisas: miles de lecturas seguidas congelan la copia > 5 s y se corta la conexión
    st=[[m for m,n in stack(c) if n=="HUD"][0]]; r={}; k=0; t0=time.time()
    while st and len(r)<5 and k<3000:
        n=st.pop(); k+=1
        if not 0x08800000<=n<0x0c000000 or n&3: continue
        d=c.d.read(n+0x10,0x14C); nm=d[:24].split(b"\0")[0].decode("latin1")
        if nm.startswith("goldStar_"): r[nm]=n
        st+=[struct.unpack_from("<I",d,0x148)[0],struct.unpack_from("<I",d,0x144)[0]]
        if k%4==0: time.sleep(.01)
    log("P",c.n,"nodos",len(r),"lecturas",k,f"{time.time()-t0:.1f} s"); return [r[f"goldStar_{i}"] for i in range(1,6)]
def fuentes(c): return [c.d.u32(c.N[i]+0x180) for i in range(5)]
def forma(c): return [tuple(round(x,2) for x in struct.unpack("<5f",c.d.read(c.N[i]+0x70,20))) for i in range(5)]
def oro(c,nm):        # se mira la IMAGEN, no el puntero: rojo - azul medio de la fila de estrellas (oro > 40, diamante < 5)
    from PIL import Image
    im=Image.open(os.path.join(OUTD,f"{nm}_p{c.n}.png")).convert("RGB"); W,H=im.size; k=H/272; x0=(W-480*k)/2
    r=[]
    for i in range(5):
        q=im.crop([int(v) for v in (x0+(376+21*i-5)*k,(44.5-5)*k,x0+(376+21*i+5)*k,(44.5+5)*k)]).resize((1,1),1+1); t=q.getpixel((0,0)); r.append(t[0]-t[2])
    log(nm,"P",c.n,"rojo-azul",r); return r
def marca(c): return (c.game() or {}).get("score",0)
def sube(meta):
    e=time.time()+45
    while marca(a)<meta:
        if fases()!=["PLAY"]*2 or time.time()>e: check(False,f"conexión perdida o PC ahogado {fases()}"); raise SystemExit(1)
        a.cmd(11,min(tg[5]//12,max(1,meta-marca(a)))); time.sleep(.6)
try:
    b.cmd(4,2); time.sleep(1); a.cmd(4,1); hasta(lambda:fases()==["PICK"]*2,60,"enlazados"); a.press("cross")
    for vuelta,v in [x for x in ((1,0),(2,0),(3,1),(4,0),(5,0)) if len(sys.argv)<3 or str(x[0]) in sys.argv[2]]:
        reparto(LARGA if vuelta<4 else CORTA,3)
        if vs(a)["versus"]!=v: a.press("rtrigger" if v else "ltrigger"); time.sleep(.6)
        toca(); bot(a,1); bot(b,1); time.sleep(3)
        for c in cs: c.N=nodos(c)
        so=a.d.u32(0x08b7d824); tg=[a.d.u32(so+0x30C+4*i) for i in range(6)]; FU=[fuentes(c) for c in cs]; XY=[forma(c) for c in cs]; log("umbrales",tg,"vuelta",vuelta,"versus",v)
        if v:
            a.cmd(11,tg[5]*2); time.sleep(2); check(fuentes(a)==FU[0],"VERSUS: sin diamantes"); abandona(); continue
        sube(int(tg[5]*1.02)); time.sleep(2); check(fuentes(a)==FU[0] and fuentes(b)==FU[1],f"{vuelta}: con +2 % siguen doradas"); a.shot(f"{vuelta}_doradas"); vuelta>2 or check(min(oro(a,f"{vuelta}_doradas"))>40,f"{vuelta}: se VEN doradas")
        if vuelta==5:      # doradas y nada más: el resumen las enseña doradas
            hasta(lambda:fases()==["END"]*2,60,"final"); time.sleep(4); [c.shot("resumen5") for c in cs]; cierra_resumen(); continue
        a.cmd(11,int(tg[5]*1.052)-marca(a))
        for k in range(10): a.shot(f"{vuelta}_salto{k}"); time.sleep(.03)
        time.sleep(1); check(all(x!=y for c,f in zip(cs,FU) for x,y in zip(fuentes(c),f)),f"{vuelta}: diamante en las dos consolas")
        check([forma(c) for c in cs]==XY,f"{vuelta}: tras el salto, posición y tamaño exactos")
        for c in cs: c.shot(f"{vuelta}_diamante"); vuelta>2 or check(max(oro(c,f"{vuelta}_diamante"))<5,f"{vuelta}: se VEN de diamante en P{c.n}")
        if vuelta==1:
            for k in range(4): time.sleep(1.2); a.shot(f"giro{k}")
            a.press("start"); hasta(lambda:fases()==["PAUSE"]*2,8,"pausa"); time.sleep(1); a.shot("pausa"); a.press("cross"); hasta(lambda:fases()==["PLAY"]*2,15,"sigue"); abandona()
        elif vuelta==2: abandona()
        else:
            q=4 if vuelta==4 else 5; hasta(lambda:fases()==["END"]*2,60,"final"); [(time.sleep(.45),a.shot(f"res{vuelta}_{k}")) for k in range(12)]; time.sleep(1); [c.shot(f"resumen{vuelta}") for c in cs]; cierra_resumen()
    log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs); log("P1\n"+logs(1,("diamante","WD","fin de sesion","conexi"))[-900:]+"\nP2\n"+logs(2,("diamante","WD","fin de sesion","conexi"))[-900:])
