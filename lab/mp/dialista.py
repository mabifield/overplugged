"""1.1: el diamante en la lista de canciones, solo conectados. dialista.py <salida>"""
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
def cinco(c,nm):      # rojo - azul de las 5 estrellas del panel de la lista (480x272: x 44+19,2·i, y 89,5)
    from PIL import Image
    c.shot(nm); im=Image.open(os.path.join(OUTD,f"{nm}_p{c.n}.png")).convert("RGB"); W,H=im.size; k=H/272; x0=(W-480*k)/2; r=[]
    for i in range(5):
        q=im.crop([int(v) for v in (x0+(44.5+19*i-4)*k,85.5*k,x0+(44.5+19*i+4)*k,93.5*k)]).resize((1,1),2); t=q.getpixel((0,0)); r.append(t[0]-t[2])
    log(nm,"rojo-azul",r); return r
def lista():
    e=time.time()+20          # tras una canción el mod ya deja en la lista: solo se pulsa si hace falta
    while time.time()<e and top(a)!="QuickPlaySelect": a.press("cross" if top(a)=="MainMenu" else "circle"); time.sleep(3)
    check(top(a)=="QuickPlaySelect","en la lista"); time.sleep(1.5)
    for _ in range(12):       # hasta tener señalada la canción
        if a.d.u32(a.d.u32(0x08B5B38C))==CORTA: break
        a.press("down"); time.sleep(.5)
    check(a.d.u32(a.d.u32(0x08B5B38C))==CORTA,"canción señalada")
    time.sleep(1.5)
try:
    f=[B+rf"\p{n}\memstick\PSP\PLUGINS\rbmulti\diamantes.bin" for n in (1,2)]; VER="ver" in sys.argv; check(VER==all(map(os.path.exists,f)),"récords al empezar")
    b.cmd(4,2); time.sleep(1); a.cmd(4,1); hasta(lambda:fases()==["PICK"]*2,60,"enlazados"); a.press("cross")
    if not VER:
     reparto(CORTA,3); toca(); bot(a,1); bot(b,1); time.sleep(2)
     so=a.d.u32(0x08b7d824); tg=[a.d.u32(so+0x30C+4*i) for i in range(6)]; [(a.cmd(11,600000),time.sleep(.5)) for _ in range(5)]      # más que el récord que ya había (2.277.371)
     hasta(lambda:fases()==["END"]*2,60,"final"); time.sleep(5); cierra_resumen()
    d=[open(x,"rb").read() if os.path.exists(x) else b"" for x in f]; check(all(x==struct.pack("<3I",0x31414944,1,CORTA) for x in d),"apuntado en las dos consolas")
    time.sleep(2); log(top(a)); lista(); check(max(cinco(a,"conectado"))<5,"conectados: de diamante en la lista")
    a.press("down"); time.sleep(1); a.shot("otra"); a.press("up"); time.sleep(1.5); check(max(cinco(a,"vuelve"))<5,"al volver a ella, también")
    b.p.kill(); hasta(lambda:a.st()["phase"]=="OFF",12,"desconectados"); time.sleep(5); log(top(a))
    lista()
    check(min(cinco(a,"solo"))>40,"jugando solo: doradas, como siempre")
    log(f"{sum(RES)}/{len(RES)}")
finally:
    cierra(cs); log("P1\n"+logs(1,("diamante","WD","fin de sesion","conexi"))[-700:]+"\nP2\n"+logs(2,("diamante","WD","fin de sesion"))[-500:])
