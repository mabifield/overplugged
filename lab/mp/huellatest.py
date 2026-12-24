"""El invitado no tiene la custom: ¿la ofrece el anfitrión? huellatest.py <salida> [nombre] [prx]"""
import sys; OUTD=sys.argv[1]; NOM=sys.argv[2] if len(sys.argv)>2 else "ZHUELOELMIEDO"
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
import zlib
H=zlib.crc32(NOM.encode()); M2=B+r"\p2\memstick\PSP\GAME\ULES01243\MUSIC"; AP=B+r"\p2\apartada_"+NOM
if len(sys.argv)>3:
    for n in (1,2): shutil.copy2(sys.argv[3],B+rf"\p{n}\memstick\PSP\PLUGINS\rbmulti\rbmulti.prx")
def punt(c):
    for h in ("rbcustoms","rbmulti"):
        m=[m for m in c.d.call("hle.module.list")["modules"] if m["name"]==h][0]; log(f"P{c.n}",h,hex(m["address"]),m["size"])
    t=c.d.u32(0x08c0b8dc); n=c.d.u32(t+0x30)
    for i in range(n):
        if c.d.u32(t+0x34+i*0x114)==H: p=c.d.u32(t+0x3c+i*0x114); log(f"P{c.n} entrada {i} de {n}, nombre en {p:#x}",c.d.read(p,20)); return
    log(f"P{c.n} no está en la lista ({n})")
if os.path.isdir(os.path.join(M2,NOM)): os.rename(os.path.join(M2,NOM),AP)
MODO=os.environ.get("MODO","falta")      # falta | sinbeat | sinficheros (se borran tras arrancar)
D2=os.path.join(M2,NOM)
if MODO=="sindlc": os.rename(M2,M2+"_apartada"); os.mkdir(M2)   # un invitado sin ningún DLC oficial (ni la custom)
# malo = BEATMATCH del tamaño normal pero lleno de ceros: la huella no lo ve y tiene que saltar la red de seguridad
if MODO not in ("falta","sindlc"): shutil.copytree(AP,D2)
if MODO=="sinbeat": os.remove(os.path.join(D2,"BEATMATCH.STR.EDAT"))
if MODO=="malo": f_=os.path.join(D2,"BEATMATCH.STR.EDAT"); n=os.path.getsize(f_); open(f_,"wb").write(bytes(n))   # ceros: la huella no lo nota
def ofrece():
    a.press("start"); time.sleep(.5); a.press("cross")
    if MODO in ("sinbeat","malo"): time.sleep(2); b.shot("pregunta"); check('recibo:' not in logs(2,("recibo:",)),"pregunta antes de borrar"); b.press("cross")
    if MODO=="sindlc":
        time.sleep(3); [c.shot("sindlc") for c in cs]; check(all(c.st()['phase']=='SETUP' for c in cs) and "ofrezco" not in logs(1,("ofrezco",)),"sin DLC: avisa y no deja empezar"); return
    espera(lambda: 'recibo:' in logs(2,("recibo:",)),35); time.sleep(4)
    a.press("start"); time.sleep(.5); a.press("cross"); check(espera(lambda: all(c.st()['phase']=='PLAY' for c in cs),35),"recibida y tocando los dos")
def espera(f,s):
    e=time.time()+s
    while time.time()<e:
        if f(): return 1
        time.sleep(.4)
    log("agotado el tiempo"); return 0
cs=[]
try:
    a=C(1); cs.append(a); time.sleep(3); b=C(2); cs.append(b)
    for c in cs: c.conn()
    time.sleep(6)
    for k in range(40):
        for c in cs:
            if c.base is None:
                try: c.find()
                except Exception: pass
        ts=[c.st()['top'] if c.base else '' for c in cs]
        if all(t=="MainMenu" for t in ts): break
        for c,t in zip(cs,ts):
            if t!="MainMenu": c.press("cross")
        time.sleep(1.2)
    log(ts); time.sleep(2)
    for c in cs: punt(c)
    if MODO=="sinficheros": shutil.rmtree(D2)
    a.cmd(4,1); time.sleep(1); b.cmd(4,2)
    e=time.time()+60
    while time.time()<e and not all(c.st()['phase']=='PICK' for c in cs): time.sleep(.5)
    a.cmd(12,H); e=time.time()+40
    while time.time()<e and a.st()['top']!="QuickPlaySelect": time.sleep(.5)
    time.sleep(3); a.press("cross"); time.sleep(4); a.press("cross"); time.sleep(5)
    for c in cs: log(f"P{c.n}",c.st()); c.shot("reparto")
    ofrece()
    for c in cs: log(f"P{c.n}",c.st()['phase'],stack(c)); c.shot("despues")
    if MODO in ("sinbeat","malo"): check(not os.path.isdir(os.path.join(M2,"COPIA_"+NOM)),"la dañada se ha borrado")
    log("carpeta en el invitado:",os.path.isdir(os.path.join(M2,NOM)))
    for n in (1,2): print(n,logs(n,("huella","custom","ofrezco","recibo","envio","elegida","cargar","no tengo","espera","rbcustoms"))); print(open(B+rf"\p{n}\memstick\PSP\PLUGINS\rbcustoms\log.txt",encoding="utf-8",errors="replace").read()[-900:] if n==2 else "")
finally:
    cierra(cs); time.sleep(2)
    RB=B+r'\p2\memstick\PSP\PLUGINS\rbmulti\recibidas.bin'
    if os.path.exists(RB): os.remove(RB)      # el laboratorio queda sin canciones apuntadas
    if MODO=="sindlc" and os.path.isdir(M2+"_apartada"):
        shutil.rmtree(M2); os.rename(M2+"_apartada",M2)      # M2 solo tiene lo recibido en esta prueba
    if os.path.isdir(AP):
        if os.path.isdir(os.path.join(M2,NOM)): shutil.rmtree(os.path.join(M2,NOM))
        os.rename(AP,os.path.join(M2,NOM))
