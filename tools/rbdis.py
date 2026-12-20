# Desensamblador rápido del EBOOT EUR (capstone MIPS32 LE). Uso: dis.py addr [n_antes] [n_despues]
import struct,sys
from capstone import *
ELF=r'E:\Claude Code\RockBandModded\work\EBOOT.elf'
d=open(ELF,'rb').read()
ph=struct.unpack_from('<I',d,0x1c)[0]
_,OFF,VA,_,FS,MS,_,_=struct.unpack_from('<8I',d,ph)
md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32+CS_MODE_LITTLE_ENDIAN)
def word(a): return struct.unpack_from('<I',d,OFF+a-VA)[0]
def dis(a,b=8,f=8):
    s=a-4*b
    for ins in md.disasm(d[OFF+s-VA:OFF+s-VA+4*(b+f+1)],s):
        print(('>>' if ins.address==a else '  '),hex(ins.address),ins.mnemonic,ins.op_str)
if __name__=='__main__':
    a=int(sys.argv[1],16); b=int(sys.argv[2]) if len(sys.argv)>2 else 8; f=int(sys.argv[3]) if len(sys.argv)>3 else 8
    dis(a,b,f)
