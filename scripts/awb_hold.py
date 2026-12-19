"""Build the M8 2.014 Refined Edition with a volatile AWB Hold."""
import json
import refined
from atelier import require, sha, lut
from sources import SRC

arm = refined.cl.ui.edition.d
asm = refined.aw.m8_asm
source = SRC/'awb_hold.s'
OUT = refined.OUT.with_name('M8-Atelier-2_014-refined-hold.upd')
FOLDER = OUT.parent/'Refined-Hold'
DIGEST = '0a3f750a6de42ec5996d6410c5d5f55b0b51d98bccc83db74dfe09e0b9faf61a'
BASE = 0x20000
REGIONS = [(0x2703c, 0x27090), (0x29064, 0x29104), (0x2c92c, 0x2c9f4)]
# Address, exact displaced ARM instruction, replacement entry, branch type.
HOOKS = [
    (0x26850, '082081e5', 'restore', arm.b),
    (0x26898, '00308ce5', 'reset', arm.b),
    (0x26908, '003082e5', 'save', arm.b),
    (0x2b67c, '1eff2f11', 'request', arm.b),
    (0x3b5c8, 'bc901be5', 'sample', arm.b),
    (0x2bb48, '72005113', 'key', arm.bne),
    (0x2c378, '022882e2', 'hint', arm.bl),
]

def audit(base, candidate):
    require(sha(base)==refined.DIGEST and len(candidate)==len(base),'Unexpected base or size')
    start,size = lut.wad(base)['PXA']
    require(lut.wad(candidate)==lut.wad(base),'Changed container')
    restored = bytearray(candidate)
    for lo,hi in REGIONS+[(addr,addr+4) for addr,*_ in HOOKS]:
        require(BASE<=lo<hi<=BASE+size,'ARM bounds')
        span = slice(start+lo-BASE,start+hi-BASE)
        require(base[span]!=candidate[span],f'Missing change at {lo:#x}')
        restored[span] = base[span]
    require(bytes(restored)==base,'Changes outside the Hold patch')

def build():
    base = refined.verify()
    pxa = arm.pxa_of(base)
    start,size = lut.wad(base)['PXA']
    require(base[start:start+size]==pxa,'ARM layout')
    require(pxa[0xb304:].startswith(b'Applies only with WB set to Auto\0'),'Unexpected WB help')
    code = asm.assemble(str(source))
    origin = REGIONS[0][0]
    syms = {k:origin+v for k,v in asm.symbols(str(source)).items()}
    edits = {}
    for (lo,hi),label in zip(REGIONS,['first_end','second_end','third_end']):
        end = syms[label]
        require(lo<end<=hi and end%4==0,'Hold routine overflow')
        require(not refined.aw.info.refs_into(pxa,lo,hi),'Existing ARM reference')
        require(pxa[lo-BASE:hi-BASE]==arm.UDF*((hi-lo)//4),'Occupied padding')
        edits[lo] = code[lo-origin:end-origin]
        require(len(edits[lo])==end-lo,'Incomplete ARM code')
    for addr,expected,name,branch in HOOKS:
        require(pxa[addr-BASE:addr-BASE+4]==bytes.fromhex(expected),f'Hook {addr:#x}')
        dest = syms[name]
        require(dest%4==0 and any(lo<=dest<lo+len(edits[lo]) for lo,_ in REGIONS),'Bad target')
        edits[addr] = branch(addr,dest)
    image = bytearray(base)
    for addr,blob in edits.items():
        pos = start+addr-BASE
        image[pos:pos+len(blob)] = blob
    image = bytes(image)
    audit(base,image)
    return image,dict(base=refined.DIGEST,image=sha(image),bytes=len(image),
                      source_sha256=sha(source.read_bytes()),
                      arm_edits={hex(a):len(b) for a,b in sorted(edits.items())},
                      changed_bytes=sum(x!=y for x,y in zip(base,image)),
                      status='Refined Edition with AWB Hold. Tested on a Leica M8 running 2.014.')

def verify():
    image,meta = build()
    require(sha(image)==DIGEST and OUT.read_bytes()==image and
            json.loads(OUT.with_suffix('.json').read_text())==meta,'Hold build readback mismatch')
    return image

if __name__=='__main__':
    image,meta = build()
    require(sha(image)==DIGEST,'Unexpected AWB Hold build')
    for path,blob in [(OUT,image),(OUT.with_suffix('.json'),(json.dumps(meta,indent=2)+'\n').encode())]:
        if path.exists():
            require(path.read_bytes()==blob,f'Refusing to overwrite {path}')
        else:
            with path.open('xb') as f:
                f.write(blob)
    print(sha(verify()),OUT)
