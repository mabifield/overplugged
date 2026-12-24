"""Repite la intro con sonido y la corta con START al azar. introtortura.py <salida> <segundos> [semilla]"""
import sys,random; OUTD=sys.argv[1]; SEG=float(sys.argv[2]); rr=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 1)
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
shutil.copy2(r"E:\Claude Code\SteamDeck-RockBandMP\rbu-multiplayer-unstable\dist\rbmulti\rbmulti.prx",B+r"\p1\memstick\PSP\PLUGINS\rbmulti\rbmulti.prx")
a=C(1); n=0; w=0
def esp(m,t=12):
    f=time.time()+t
    while time.time()<f:
        if top(a)==m: return 1
        time.sleep(.05)
    raise SystemError("no llega a "+m+": "+top(a))
try:
    a.conn(); e=time.time()+50; pul=0
    while time.time()<e:
        try: s=[x for _,x in stack(a)]
        except Exception: s=None
        if s and s[-1]=="ConfirmationPopup" and time.time()-pul>4: pul=time.time(); time.sleep(1); a.press("cross")
        elif s and "_Logo" in s[-1]: a.press("cross"); time.sleep(.4)
        elif s and s[-1]=="StartScreen": break
        time.sleep(.05)
    fin=time.time()+SEG; w=rr.uniform(.2,3.8); time.sleep(w); a.press("start"); esp("MainMenu"); n=1; a.find()
    while time.time()<fin:
        time.sleep(rr.uniform(.6,1.2)); a.press("circle"); esp("StartScreen"); time.sleep(.45); a.cmd(40,0,1); w=rr.uniform(.05,3.8); time.sleep(w); a.press("start"); esp("MainMenu"); n+=1
    log("BIEN",n,"vueltas sin caerse")
except BaseException as ex: log("FALLO en la vuelta",n,"corte a los %.2f s"%w,repr(ex)[:110]); time.sleep(1); log("salida del proceso",a.p.poll()); print(logs(1,("inicio","rror","ui:","GE"))[-600:])
finally: cierra([a])
