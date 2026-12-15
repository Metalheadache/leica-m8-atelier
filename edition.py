"""Build a pinned M8 Performance Edition from the verified Tri-X repair."""
from pathlib import Path
import json
from struct import pack, unpack_from
import trix_fix as fix
from atelier import require,sha,lut
a=fix.awb
d=a.film.d
SOURCE=Path(__file__).with_suffix('.s')
OUTPUT=fix.OUTPUT.with_name('M8-Atelier-2_014-performance.upd')
DIGEST='fcf6a46cefb37c3614f9150c647e0802035cb619be7f181a29e7aa1120ce06dd'
HARDWARE_STATUS = (
    'Verified on one physical Leica M8 upgraded from stock firmware 2.014. '
    'The update succeeded. Startup, SD card operation and all camera functions worked as expected.'
)
REGIONS=((0x2683c,0x26a68),(0x29180,0x29420))

def assembly():
    code=a.m8_asm.assemble(str(SOURCE))
    symbols={k:0x2683c+v for k,v in a.m8_asm.symbols(str(SOURCE)).items()}
    require(symbols['start']==REGIONS[0][0] and symbols['sd_stub']==REGIONS[1][0],'Wrong layout')
    for (lo,hi),end in zip(REGIONS,('first_end','second_end')):
        require(lo<symbols[end]<=hi and code[lo-0x2683c:lo-0x2683c+8]==bytes.fromhex('0000a0e31eff2fe1'),
                'Diagnostic region overflow or missing stub')
    return code,symbols

def build():
    original=fix.verify()
    code,s=assembly()
    pxa=d.pxa_of(original)
    base=lut.wad(original)['PXA'][0]-a.info.PXA_BASE
    edits={}
    def edit(addr,old,new):
        old=bytes.fromhex(old) if isinstance(old,str) else old
        new=bytes.fromhex(new) if isinstance(new,str) else new
        require(len(old)==len(new) and original[base+addr:base+addr+len(old)]==old,
                f'Wrong patch site {addr:#x}')
        require(all(addr+len(new)<=k or addr>=k+len(v) for k,v in edits.items()),'Overlap')
        edits[addr]=new
    for (lo,hi),end,ref in zip(REGIONS,('first_end','second_end'),(0x2def8,0x2dd68)):
        require(a.info.refs_into(pxa,lo,hi)==[f'word 0x{ref:X} = 0x{lo:X}'],'Unexpected external reference')
        edit(lo,original[base+lo:base+s[end]],code[lo-0x2683c:s[end]-0x2683c])
    # Fixed BSS range. One initial word and 74,630 pairs.
    require(unpack_from('<II',pxa,0x420)==(0xf1bb0,0x1837e0),'Unexpected BSS')
    edit(0x20124,'020051e10200000a040081e4020051e1fcffff9a','040081e4040081e4040081e4020051e1fbffff9a')
    edit(0x21758,'b030c0e1',d.bl(0x21758,s['reset']))
    edit(0x21998,'bdffffea',d.b(0x21998,s['restore']))
    edit(0x2bbac,'003082e5',d.b(0x2bbac,s['save']))
    edit(0x2bc4c,'b0219fe5',d.bl(0x2bc4c,s['scope']))
    edit(0x44f10,'8c4f0400',pack('<I',s['quick']))
    edit(0x2c628,'c0f19f15',d.bne(0x2c628,s['timer']))
    edit(0x2b39c,'d0209fe5',d.bl(0x2b39c,s['brand']))
    edit(0x33f68,'bce2d1e1',d.bl(0x33f68,s['capture']))
    edit(0x33b30,'6130a0e3','6230a0e3')
    edit(0x3d820,'8339a0e3',d.b(0x3d820,s['early']))
    out=bytearray(original)
    for k,v in edits.items():
        require(0x20000<=k<k+len(v)<=0x20000+len(pxa),'Outside PXA')
        out[base+k:base+k+len(v)]=v
    out=bytes(out)
    require(len(out)==len(original) and out[:base+0x20000]==original[:base+0x20000] and
            out[base+0x20000+len(pxa):]==original[base+0x20000+len(pxa):],'Changed outside ARM')
    require(sha(out)==DIGEST,'Unexpected build')
    return out,dict(candidate_sha256=sha(out),base_sha256=fix.DIGEST,bytes=len(out),
                    changed_bytes=sum(x!=y for x,y in zip(d.pxa_of(out),pxa)),
                    arm_edits={hex(k):len(v) for k,v in edits.items()},
                    status=HARDWARE_STATUS,
                    fine_quality=98,basic_quality=94,quick_raw='Double Up in JPG Fine',
                    source_sha256=sha(SOURCE.read_bytes()))

def verify():
    data,meta=build()
    require(sha(data)==DIGEST and OUTPUT.read_bytes()==data and
            json.loads(OUTPUT.with_suffix('.json').read_text())==meta,'Readback mismatch')
    return data

if __name__=='__main__':
    data,meta=build()
    require(sha(data)==DIGEST,'Release hash required')
    if not OUTPUT.exists():
        with OUTPUT.open('xb') as f: f.write(data)
        with OUTPUT.with_suffix('.json').open('x') as f: f.write(json.dumps(meta,indent=2)+'\n')
    print(sha(verify()))
