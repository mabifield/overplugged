"""Arranques en frío cortando la primera intro. introfrio.py <salida> <segundos>"""
import sys,random,threading; OUTD=sys.argv[1]; SEG=float(sys.argv[2]); rr=random.Random(7)
exec(open(r"E:\Claude Code\RockBandModded\CUSTOMS\lab\mp\comun.py",encoding="utf-8").read())
fin=time.time()+SEG; R=[]
def ronda(n):
    k=0
    while time.time()<fin-25:
        k+=1; fase="arranque"; w=rr.uniform(1.4,2.6) if k%2 else rr.uniform(.1,3.9); a=C(n)
        try:
            a.conn(); e=time.time()+50; pul=0; s=None
            while time.time()<e:
                try: s=[x for _,x in stack(a)]
                except OSError: raise
                except Exception: s=None
                if s and s[-1]=="ConfirmationPopup" and time.time()-pul>4: pul=time.time(); time.sleep(1); a.press("cross")
                elif s and "_Logo" in s[-1]: a.press("cross"); time.sleep(.4)
                elif s and s[-1]=="StartScreen": break
                time.sleep(.05)
            fase="intro"; time.sleep(w); a.shot(f"f{k}"); fase="START"; a.press("start"); fase="tras START"; e=time.time()+8
            while time.time()<e and top(a)!="MainMenu": time.sleep(.05)
            fase="menú"; ok=top(a)=="MainMenu"; time.sleep(1); top(a); R.append(ok); log(f"p{n} vuelta {k}","BIEN" if ok else "FALLO "+top(a),"corte %.2f"%w)
        except BaseException as ex:
            time.sleep(1.5); R.append(False); log(f"p{n} vuelta {k} CAÍDA en «{fase}» corte {w:.2f}",repr(ex)[:90],"proceso",a.p.poll()); print(open(B+rf"\p{n}\memstick\PSP\PLUGINS\rbmulti\log.txt",encoding="utf-8",errors="replace").read()[-400:],flush=True)
        try: a.p.kill()
        except Exception: pass
        time.sleep(1)
T=[threading.Thread(target=ronda,args=(n,)) for n in (1,2)]; [ (t.start(),time.sleep(3)) for t in T]; [t.join() for t in T]
log("TOTAL",sum(R),"de",len(R))
