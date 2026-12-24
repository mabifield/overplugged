"""START a mitad de la intro, vuelta desde el menú y salida otra vez. introskip.py <salida>"""
import sys; OUTD=sys.argv[1]
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
from PIL import Image
a=C(1)
def esp(m,q,t=15):
    f=time.time()+t
    while time.time()<f and top(a)!=m: time.sleep(.1)
    return check(top(a)==m,q+": "+top(a))
try:
    a.conn(); e=time.time()+50; pul=0
    while time.time()<e:
        try: s=[n for _,n in stack(a)]
        except Exception: s=None
        if s and s[-1]=="ConfirmationPopup" and time.time()-pul>4: pul=time.time(); time.sleep(1); a.press("cross")
        elif s and "_Logo" in s[-1]: a.press("cross"); time.sleep(.4)
        elif s and s[-1]=="StartScreen": break
        time.sleep(.05)
    time.sleep(float(sys.argv[2]) if len(sys.argv)>2 else 1.9); a.shot("mitad"); log("pulso START"); a.press("start"); log("pulsado"); [a.shot(f"sal{i}") for i in range(4)]; esp("MainMenu","START a mitad de la intro"); time.sleep(2); a.shot("menu")
    a.press("circle"); time.sleep(1.5); log("tras círculo",top(a)); a.shot("circulo")
    if top(a)=="ConfirmationPopup": a.press("up"); a.press("cross")
    if esp("StartScreen","vuelta a la pantalla de inicio"):
        [a.shot(f"v{i}") for i in range(4)]; time.sleep(4); a.shot("vuelta"); a.press("start"); esp("MainMenu","y al menú otra vez"); time.sleep(2); a.shot("menu2")
    print(logs(1,("inicio","rror","ui:","GE"))); log(f"{sum(RES)}/{len(RES)}")
except Exception as ex: log("EXCEPCION",repr(ex)[:120]); time.sleep(1); log("proceso",getattr(a.p,"poll",lambda:"?")()); print(open(B+r"\p1\memstick\PSP\PLUGINS\rbmulti\log.txt",encoding="utf-8",errors="replace").read()[-500:])
finally: cierra([a])
import glob
F=[OUTD+rf"\{n}_p1.png" for n in ("mitad","sal0","sal1","sal2","sal3","menu","circulo","v0","v1","v3","vuelta","menu2")]; F=[f for f in F if os.path.exists(f)]
S=Image.new("RGB",(4*600,3*312)); [S.paste(Image.open(f).convert("RGB").resize((600,311)),((i%4)*600,(i//4)*312)) for i,f in enumerate(F)]; S.save(OUTD+r"\hoja.png")
