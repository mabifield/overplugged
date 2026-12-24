import sys,struct,time; sys.path.insert(0,r"E:\Claude Code\RockBandModded\work\scripts")
from ppdbg import PPDbg
for port in (45681,45682):
    d=PPDbg(port); r=d.u32; s=r(0x08b7d824); f=lambda a: struct.unpack("<f",d.read(a,4))[0]
    print(port,"t",f(r(0x08b7d828)+0x658))
    for t in range(4):
        v=s+0x58+t*0xc
        for base in (v,):
            p,n=r(base),r(base+4)
            if p>0x08800000 and 0<n<16: print("  solo tabla",t,[struct.unpack("<ffiii",d.read(p+i*20,20)) for i in range(n)])
        k=r(r(s+0xd4)+4*t)*4; o=r(r(r(r(s+0xec)+k))+4*t); i=r(r(r(r(r(r(s+0x104)+k))))+4*t)
        dat,n=r(o+8),r(o+0x10); G=d.read(dat,n*20); F=d.read(r(i+4),n)
        m=[struct.unpack_from("<f",G,j*20)[0] for j in range(n) if F[j]&4]
        print("  pista",t,"notas",n,"borradas",len(m),(m[0],m[-1]) if m else "")
