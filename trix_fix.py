"""Repair the AWB build's Tri-X selector without changing the film rendering tables."""
import json
import awb_build as awb
from atelier import sha, require, lut

OUTPUT=awb.OUTPUT.with_name('M8-Atelier-2_014-trix-fix-experimental.upd')
DIGEST='f40b34553776f2358d41ca37cf73689f3e17b46d06cd95626c5c1b0b4d6fb22e'

def build():
    original=awb.verify()
    _,symbols=awb.arm()
    addr=symbols['recipes']+12
    offset=lut.wad(original)['PXA'][0]-awb.info.PXA_BASE+addr
    require(addr==0x2b0a0 and original[offset:offset+4]==bytes([0,0,3,0]),'Unexpected Tri-X recipe')
    # Profile +8 selects the tone curve, +6 selects the matrix pair.
    fixed=original[:offset+1]+bytes([3,0])+original[offset+3:]
    require(sha(fixed)==DIGEST,'Unexpected output')
    return fixed,dict(base_sha256=sha(original),candidate_sha256=DIGEST,bytes=len(fixed),
                      changed_file_offsets=[offset+1,offset+2],recipe='sRGB, contrast Medium High, saturation Low',
                      status='Hardware verification pending. Reselect Tri-X after installation.')

def verify():
    data,report=build()
    require(OUTPUT.read_bytes()==data and json.loads(OUTPUT.with_suffix('.json').read_text())==report,
            'Readback mismatch')
    return data

if __name__=='__main__':
    data,report=build()
    if not OUTPUT.exists():
        with OUTPUT.open('xb') as f: f.write(data)
        with OUTPUT.with_suffix('.json').open('x') as f: f.write(json.dumps(report,indent=2)+'\n')
    print(sha(verify()))
