# Construye el conjunto de direcciones absolutas referenciadas por el código EUR (lui + addiu/lw/sw/ori...)
import struct,collections
d=open(r'E:\Claude Code\RockBandModded\work\EBOOT.elf','rb').read()
ph=struct.unpack_from('<I',d,0x1c)[0]
_,OFF,VA,_,FS,MS,_,_=struct.unpack_from('<8I',d,ph)
n=FS//4
W=[struct.unpack_from('<I',d,OFF+i*4)[0] for i in range(n)]
MEMOPS=(0x09,0x23,0x2b,0x31,0x39,0x20,0x21,0x24,0x25,0x28,0x29,0x0d,0x22,0x26,0x2a,0x2e,0x35,0x3d)
def build(window=48):
    refs=collections.defaultdict(list)
    for i in range(n):
        w=W[i]
        if w>>26!=0x0f: continue
        rt=(w>>16)&31; hi=(w&0xffff)<<16
        if rt==0: continue
        for j in range(i+1,min(n,i+window)):
            x=W[j]; op=x>>26
            if op in MEMOPS and ((x>>21)&31)==rt:
                imm=x&0xffff
                v=(hi|imm) if op==0x0d else (hi+(imm-0x10000 if imm&0x8000 else imm))&0xffffffff
                refs[v].append(VA+j*4)
            if op==0x0f and ((x>>16)&31)==rt: break
            # crude: stop if rt is written by an ALU/load op
            if op in (0x09,0x23,0x0d,0x20,0x21,0x24,0x25) and ((x>>16)&31)==rt and ((x>>21)&31)!=rt: break
    return refs

GP=0x08b622e0
def gprefs(lo,hi):
    out={}
    for i in range(n):
        x=W[i]; op=x>>26
        if op in MEMOPS and ((x>>21)&31)==28:
            imm=x&0xffff; v=(GP+(imm-0x10000 if imm&0x8000 else imm))&0xffffffff
            if lo<=v<hi: out.setdefault(v,[]).append(VA+i*4)
    return out
