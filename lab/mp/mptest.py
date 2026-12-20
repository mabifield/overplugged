"""Dos PPSSPP con rbmulti + rbcustoms. mptest.py <salida> <idcancion> [segundos_max]"""
import sys,os,time,struct,json
sys.path.insert(0,r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
from emushot import launch,wshot
B=r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp"; ISO=r"E:\Claude Code\RockBandModded\Rock Band Unplugged EUR.PSP-LoCAL.iso"
F=['phase','role','my','host','frame','net','peers','sent','applied','dropped','out','ack','inx','rx','off','song','fb','stalls']
PH=['OFF','MENU','LINK','PICK','SETUP','LOAD','HOLD','PLAY','PAUSE','END']
t0=time.time()
def log(*a): print(f"{time.time()-t0:6.1f}",*a,flush=True)
class C:
    def __init__(s,n):
        s.n=n; s.p=launch([B+rf"\p{n}\PPSSPPWindows64.exe",ISO]); s.d=None; s.base=None
    def conn(s):
        for _ in range(60):
            try: s.d=PPDbg(45680+s.n); return
            except OSError: time.sleep(1)
        raise SystemExit(f"P{s.n}: sin depurador")
    def find(s):
        ms=s.d.call("hle.module.list")["modules"]
        log(f"P{s.n} modulos",[(m["name"],hex(m["address"]),m["size"]) for m in ms if "rb" in m["name"].lower()])
        m=[m for m in ms if m["name"]=="rbmulti"][0]
        data=s.d.read(m["address"],m["size"]); i=data.find(b"DBG!RMBU"); s.base=m["address"]+i if i>=0 else None
        assert s.base,"sin buzon"
    def st(s):
        r=s.d.read(s.base+36,72+32+40); v=struct.unpack("<18I",r[:72]); d=dict(zip(F,v)); d['phase']=PH[d['phase']]
        d['off']=struct.unpack("<i",struct.pack("<I",d['off']))[0]; d['song']='%08x'%d['song']
        d['top']=r[72:104].split(b"\0")[0].decode('latin1')
        x=struct.unpack("<10I",r[104:144]); d.update(phs=x[0],pha=x[1],mult=x[4]); return d
    def w(s,a,v): s.d.call("memory.write_u32",address=a,value=v&0xffffffff)
    def cmd(s,n,*a):
        for i,x in enumerate(list(a)+[0]*(6-len(a))): s.w(s.base+12+4*i,x)
        s.w(s.base+8,n); time.sleep(.3)
    def press(s,b):
        s.d.call("input.buttons.send",buttons={b:True}); time.sleep(.12); s.d.call("input.buttons.send",buttons={b:False}); time.sleep(.25)
    def game(s):
        g=s.d.u32(0x08b7d828); so=s.d.u32(0x08b7d824)
        if not 0x08800000<=g<0x0c000000: return None
        fl=lambda a: struct.unpack("<f",struct.pack("<I",s.d.u32(a)))[0]
        return dict(tick=round(fl(g+0x658)),score=s.d.u32(g+0x688),mult=fl(g+0x68c) if 0 else None,en=[round(fl(g+0xd0+i*0x130),2) for i in range(4)],fin=[s.d.u32(g+0x164+i*0x130) for i in range(4)],force=s.d.u32(0x08b7d80c))
    def shot(s,nm):
        try: wshot(s.p,os.path.join(OUT,f"{nm}_p{s.n}.png"))
        except Exception as e: log("captura",e)
OUT=sys.argv[1]; SONG=int(sys.argv[2],16); MAXS=int(sys.argv[3]) if len(sys.argv)>3 else 400
os.makedirs(OUT,exist_ok=True)
def until(f,secs,what,step=.5):
    e=time.time()+secs
    while time.time()<e:
        if f(): log("OK",what); return True
        time.sleep(step)
    log("TIEMPO AGOTADO",what)
    for c in cs: log(c.n,c.st(),c.game()); c.shot("timeout")
    raise SystemExit(1)
a=C(1); time.sleep(3); b=C(2); cs=[a,b]
try:
    for c in cs: c.conn()
    time.sleep(8)
    for c in cs: c.press("cross")
    time.sleep(12)
    for c in cs: c.find()
    for k in range(20):
        ts=[c.st()['top'] for c in cs]; log(ts)
        if all(t=="MainMenu" for t in ts): break
        for c,t in zip(cs,ts):
            if t!="MainMenu": c.press("cross")
        time.sleep(3)
    a.cmd(4,1); time.sleep(1); b.cmd(4,2)
    until(lambda: all(c.st()['phase']=='PICK' for c in cs),60,"enlazados")
    a.cmd(12,SONG)
    a.press("cross"); until(lambda:a.st()['top']=="QuickPlaySelect",20,"lista anfitrion"); time.sleep(4); a.shot("lista")
    a.press("cross"); until(lambda:a.st()['top']=="Difficulty",15,"dificultad"); time.sleep(1)
    for _ in range(3): a.press("down")
    a.press("cross"); until(lambda:a.st()['phase']=='SETUP',10,"reparto")
    time.sleep(2)
    for c in cs: c.shot("reparto"); log(c.n,c.st())
    a.press("start"); time.sleep(.5); a.press("cross")
    until(lambda: all(c.st()['phase']=='PLAY' for c in cs),120,"en marcha")
    for c in cs: c.w(0x08b7d808,c.d.u32(0x08b7d808)|1|(0x2000))
    te=time.time()+MAXS; k=0
    while time.time()<te:
        ss=[c.st() for c in cs]
        log(" | ".join(f"P{c.n} {s['phase']} {s['top']} off={s['off']} sent={s['sent']} ap={s['applied']} fr={s['phs']}/{s['pha']} m={s['mult']} {c.game()}" for c,s in zip(cs,ss)))
        if k in(2,8): [c.shot(f"juego{k}") for c in cs]
        k+=1
        if all(s['phase'] in('PICK','END') or s['top'] in('Success','PostSuccess') for s in ss): break
        time.sleep(5)
    time.sleep(6); [c.shot("final") for c in cs]
    for _ in range(10):
        if all(c.st()['phase']=='PICK' for c in cs): break
        for c in cs:
            if c.st()['phase']!='PICK': c.press("cross")
        time.sleep(3)
    for c in cs: log(c.n,c.st()); c.shot("vuelta")
finally:
    if not os.environ.get("KEEP"):
        for c in cs: c.p.kill()
