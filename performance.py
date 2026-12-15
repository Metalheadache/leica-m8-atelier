"""Isolated lab experiments based on the Tri-X repair. No card or startup changes."""
import struct
from pathlib import Path
import jpeg_lab as lab
import trix_fix as fix
from atelier import require,sha,lut

TABLES=Path(__file__).parent/'colour/m8_huffman.hex'
EARLY_UNIT=0x83000
NORMAL_UNIT=0x20c000

def variant(data,early=False,huffman=False):
    require(sha(data)==fix.DIGEST,'Need the exact Tri-X repair')
    base=lut.wad(data)['PXA'][0]-fix.awb.info.PXA_BASE
    out=bytearray(data)
    if early:
        # Keep Leica's reciprocal multiply. Divide the bulk unit by four.
        offset=base+0x3d820
        require(data[offset:offset+8]==bytes.fromhex('8339a0e3a22aa0e1'),'Unknown drain loop')
        require(struct.unpack_from('<I',data,base+0x3d8a4)[0]==0xfa232cf3,'Wrong reciprocal')
        out[offset:offset+8]=bytes.fromhex('833aa0e3a229a0e1')
    if huffman:
        new=[bytes.fromhex(t) for t in TABLES.read_text().splitlines()]
        require(len(new)==4,'Expected 4 Huffman tables')
        for old,t,(_,c,s,n) in zip(lab.extract(data),new,lab.LOC):
            require(sorted(old[16:])==sorted(t[16:]) and len(list(lab.codes(t)))==n,'DHT mismatch')
            out[base+c:base+c+16]=t[:16]
            out[base+s:base+s+n]=t[16:]
        require(lab.extract(out)==new,'DHT readback mismatch')
    require(len(data)==len(out),'Image size')
    return bytes(out)

if __name__=='__main__':
    data=fix.verify()
    for label,flags in [('early-write',(True,False)),('jpeg',(False,True))]:
        result=variant(data,*flags)
        print(label,sha(result),sum(x!=y for x,y in zip(data,result)))
