"""Isolated Auto WB candidate on top of the verified M8 Film page build."""
import json
import tempfile
from pathlib import Path
import film_page as film
from atelier import require,sha,lut
import m8_asm
import m8_infotest as info
import bf_split

ROOT=Path(__file__).resolve().parent
OUTPUT=film.OUTPUT.with_name('M8-Atelier-2_014-awb-experimental.upd')
CANDIDATE_SHA='b88bf199d9e22a98453a049a2214fb85a3dc70d107b5e7fbe876067411761d91'
DSP_SHA='8a812448ecd41aae30e8a576b4ae0d644679a9ec176e60636eb9d4e5b62800a0'
LO=film.LO
EXTRA=(0x2bae4,0x2be20)
SITE=0x3b54c
REQUEST=0x2b670
DSP=(0xffa020be,0xffa021e6)
DSP_BASE=0xffa00000

def dsp_block(data):
    a,n=lut.wad(data)['BF']
    blob=data[a:a+n]
    blocks=list(bf_split.blocks(blob))
    hits=[b for core,addr,size,flags,b in blocks if (core,addr,size,flags)==('A',DSP_BASE,0x4000,0)]
    require(len(hits)==1 and blob.count(hits[0])==1,'Unexpected DSP layout')
    return a+blob.index(hits[0]),hits[0]

def dsp_code():
    data=bytes.fromhex((ROOT/'colour/awb_gain.hex').read_text())
    require(len(data)==DSP[1]-DSP[0] and sha(data)==DSP_SHA,'Unexpected BF561 gain routine')
    return data

def arm():
    src=film.SOURCE.read_text()
    require(src.count('beq     show_stats')==1 and src.count('INFO Stats')==3,'Unexpected UI source')
    src=src.replace('beq     show_stats','beq     open_wb').replace('INFO Stats','INFO AWB  ')
    src+='\n'+(ROOT/'awb_request.s').read_text()+'\n'+(ROOT/'awb_page.s').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'awb.s'
        f.write_text(src)
        code=m8_asm.assemble(str(f))
        sym={k:LO+v for k,v in m8_asm.symbols(str(f)).items()}
    require(len(code)==EXTRA[1]-LO and sym['awb_stub']==EXTRA[0] and
            sym['awb_request']==REQUEST and sym['info_open']==LO+8,'ARM region mismatch')
    require(code[EXTRA[0]-LO:EXTRA[0]-LO+8]==bytes.fromhex('0000a0e31eff2fe1'),'Missing stub')
    return code,sym

def build():
    original=film.verify()
    code,sym=arm()
    pxa=film.d.pxa_of(original)
    p=lut.wad(original)['PXA'][0]-info.PXA_BASE
    require(info.refs_into(pxa,*EXTRA)==['word 0x2DAA0 = 0x2BAE4'],'Unexpected use of UI region')
    require(original[p+SITE:p+SITE+4]==bytes.fromhex('0620a0e1'),'Unexpected review request')
    bf,_=dsp_block(original)
    size=len(m8_asm.assemble(str(film.SOURCE)))
    require(LO+size<=REQUEST<sym['awb_request_end']<=film.HI,'ARM helper overflow')
    patches={
        p+LO:code[:size],
        p+REQUEST:code[REQUEST-LO:sym['awb_request_end']-LO],
        p+EXTRA[0]:code[EXTRA[0]-LO:],
        p+SITE:film.d.bl(SITE,REQUEST),
        bf+DSP[0]-DSP_BASE:dsp_code()}
    out=bytearray(original)
    for off,data in patches.items():
        out[off:off+len(data)]=data
    out=bytes(out)
    require(len(out)==len(original),'Unexpected update length')
    new=film.d.pxa_of(out)
    require(info.refs_into(new,*EXTRA)==['branch 0x2B0F8','word 0x2DAA0 = 0x2BAE4'],
            'Unexpected Auto WB dialog reference')
    # Exclude calls from our own second dialog to the shared drawing helpers.
    left,right=(addr-info.PXA_BASE for addr in EXTRA)
    external=new[:left]+pxa[left:right]+new[right:]
    require(set(info.refs_into(external,LO,film.HI))==set(film.REFS+['branch 0x3B54C']),
            'Unexpected page reference')
    for k in ('RULES','LUTS','GUI','FSL','FPGA','M16C'):
        a,n=lut.wad(original)[k]
        require(out[a:a+n]==original[a:a+n],'Unexpected '+k+' change')
    require(dsp_block(out)[0]==bf and sha(out)==CANDIDATE_SHA,'Unexpected candidate image')
    return out,dict(base_sha256=sha(original),candidate_sha256=sha(out),bytes=len(out),
                    arm_changed=sum(x!=y for x,y in zip(new,pxa)),
                    dsp_changed=sum(x!=y for x,y in zip(dsp_block(original)[1],dsp_block(out)[1])),
                    dsp_sha256=DSP_SHA,hardware_status='No physical test. New BF561 and ARM code.',
                    default='Leica Original',retention='Volatile, power cycle returns to stock AWB')

def verify():
    data,manifest=build()
    require(OUTPUT.read_bytes()==data and json.loads(OUTPUT.with_suffix('.json').read_text())==manifest,
            'Rebuild mismatch')
    return data

if __name__=='__main__':
    data,manifest=build()
    if not OUTPUT.exists():
        with OUTPUT.open('xb') as f: f.write(data)
        with OUTPUT.with_suffix('.json').open('x') as f: f.write(json.dumps(manifest,indent=2)+'\n')
    print(sha(verify()))
