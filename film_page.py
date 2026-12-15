"""Build the M8 Atelier film page from the exact Tungsten image and audited ARM source."""
from pathlib import Path
import argparse
import json
import atelier as fw
from atelier import require, sha
import m8_asm
import m8_dngpatch as d
import m8_infotest as info

SOURCE = Path(__file__).with_suffix('.s')
OUTPUT = fw.TUNGSTEN.with_name('M8-Atelier-2_014-film-page-experimental.upd')
TUNGSTEN_SHA = 'b1e5c99490d2c8a39925754c0deb84eb8af34421ddbcee8b079f35559931bd30'
CANDIDATE_SHA = '38fad2281056f0f79f8c03b21a47fa634af9c484eec3c5807027991135f9190f'
LO, HI = 0x2abd0, 0x2b6e8
REFS = ['word 0x2DAB0 = 0x2B4B0', 'word 0x2DAC0 = 0x2ABD0', 'word 0x2DACC = 0x2B0E0',
        'word 0x2DAD8 = 0x2B338', 'branch 0x44F68']


def symbols():
    return {k: LO+v for k,v in m8_asm.symbols(str(SOURCE)).items()}


def build():
    base = fw.TUNGSTEN.read_bytes()
    require(sha(base)==TUNGSTEN_SHA and base==fw.build(fw.DEFAULT.read_bytes(),tungsten=True)[0],
            'Need verified original Tungsten firmware')
    require((LO,HI)==d.REGIONS['bfmem'], 'Unexpected INFO bounds')
    code = m8_asm.assemble(str(SOURCE))
    require(len(code)<=HI-LO and len(code)%4==0, 'Invalid code size')
    syms = symbols()
    require(syms['info_open']==LO+8,'INFO entry moved')
    for label, address in [('stub',LO),('stub2',0x2b0e0),('stub3',0x2b338),('stub4',0x2b4b0)]:
        require(syms[label]==address and code[address-LO:address-LO+8]==bytes.fromhex('0000a0e31eff2fe1'),
                'Unexpected entry '+label)
    p, size = fw.lut.wad(base)['PXA']
    a,b = p+LO-info.PXA_BASE,p+HI-info.PXA_BASE
    require(p<a<b<p+size and base[p:p+size]==d.pxa_of(base), 'PXA boundaries')
    out = base[:a] + code + d.UDF*((HI-LO-len(code))//4) + base[b:]
    require(len(out)==len(base) and out[:a]+base[a:b]+out[b:]==base, 'Changed outside INFO')
    require(info.refs_into(d.pxa_of(out), LO, HI)==REFS, 'Unexpected external reference')
    require(sha(out)==CANDIDATE_SHA, 'Image differs from reviewed assembly')
    return out,dict(candidate_sha256=sha(out),tungsten_sha256=TUNGSTEN_SHA,stock_sha256=fw.STOCK,
                    bytes=len(out),source_sha256=sha(SOURCE.read_bytes()),code_sha256=sha(code),
                    changed_bytes=sum(x!=y for x,y in zip(base[a:b],out[a:b])),
                    allowed_file_range_end_exclusive=[a,b],hardware_status='Experimental, no physical test of this build')


def verify():
    data,report = build()
    require(OUTPUT.read_bytes()==data and json.loads(OUTPUT.with_suffix('.json').read_text())==report,
            'Build or manifest mismatch')
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    if not parser.parse_args().verify:
        data,report=build()
        manifest=OUTPUT.with_suffix('.json')
        require(not manifest.exists() and not OUTPUT.exists(),'Refusing to overwrite an existing build')
        with OUTPUT.open('xb') as f: f.write(data)
        with manifest.open('x') as f: f.write(json.dumps(report,indent=2)+'\n')
    print(OUTPUT,sha(verify()))
