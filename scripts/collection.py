"""M8 Atelier Collection. Build a separate candidate after build_edition.py."""
import json
from pathlib import Path
import tempfile
import numpy as np

import atelier as fw
import atelier_ui as ui
import film
from atelier import gamma, lut, require, sha
from sources import SRC

OUTPUT=ui.OUTPUT.with_name('M8-Atelier-2_014-collection-3.upd')
DIGEST='e8774caa8ed64c39e1d57c44bb19b07372567b86932cc87bfb29a18ad0bdf90e'
FOLDER=OUTPUT.parent/'Collection-3'
STATUS='Experimental. Emulator evaluation only. No physical M8 validation.'
# Label, DSP colour space, saturation index, contrast index, description.
LOOKS=[
    ('Leica Classic',1,2,2,'Original Leica colour'),
    ('Portrait 160',2,2,2,'Soft daylight portraits'),
    ('Velvia 100',1,4,4,'Vivid blues, rich greens and strong contrast'),
    ('Tungsten 800',0,2,2,'Dusk and artificial light'),
    ('Tri-X 400',1,0,3,'Everyday monochrome with softer highlights'),
    ('Double-X 5222',2,0,4,'Deeper monochrome cinema print'),
]
SPACES=('Adobe RGB','sRGB','ECI RGB')
# The menu and BF561 number Adobe RGB and sRGB in opposite order.
RECIPES=[((1,0,2)[space],contrast,sat) for _,space,sat,contrast,_ in LOOKS]


def double_x(x):
    profiles=json.loads((film.DIR/'doublex.json').read_text())
    neg,pr=(np.array(profiles[k]).T for k in ('5222_9','2302_7'))
    mid=np.log10(8/250)
    density=np.interp(mid+np.log10(x.clip(1e-6)/.18),*neg)
    exposure=np.interp(mid,*neg)+np.interp(.68,*pr[::-1])
    trans=10**-np.interp(exposure-density,*pr)
    return 255*film.srgb((trans-trans[0])/(trans[-1]-trans[0]))


def tables(base):
    g=gamma(base)
    x=np.arange(2048)/2047
    standard=np.array(lut.curve(base,g,7),float)
    matrices=np.array([lut.matrix(base,g,i) for i in (14,15)])
    edits={}
    def put(index,curve,pair=None):
        _,space,sat,contrast,_=LOOKS[index]
        t=np.rint(curve)
        # No early white or additional black clipping. Keep one code for paper white.
        t=np.where(standard==0,0,np.clip(t,1,254))
        t[-1]=255
        require(t.shape==(2048,) and np.all(np.diff(t)>=0),'Tone reversal')
        edits[g+lut.CURVE_OFF+2048*(5*space+contrast)]=t.astype('uint8').tobytes()
        if pair is not None:
            for side,m in enumerate(pair):
                edits[g+lut.MAT_OFF+18*(10*space+2*sat+side)]=fw.encode(m)

    # Original yellow mix and lower midtones. Ease the shoulder towards white
    # across a longer interval instead of holding the final codes flat.
    old=np.array(lut.curve(base,g,8),float)
    shoulder=np.interp(x,[.30,.45,.60,.75,.90,1],[0,3,5,5,3,0])
    tri=np.maximum.accumulate(old-shoulder)
    put(4,tri)
    gray=np.array([.23,.59,.18]) @ matrices
    xx=.76*double_x(x)+.24*standard
    # Encode grey for the actual ECI working space, preserving equal channel rows.
    put(5,255*lut.space_tools(2)[1](film.linear(xx/255)),np.repeat(gray[:,None,:],3,axis=1))

    stock=fw.DEFAULT.read_bytes()
    require(sha(stock)==fw.STOCK,'Unexpected Leica reference')
    profile=json.loads((film.DIR/'velvia.json').read_text())
    require((profile['source'],profile['credit'],profile['grade'],profile['space'],
             profile['stock'],profile['print_stock'])==
            (film.PIN,film.CREDIT,'velvia',1,'fujifilm_velvia_100',None),'Unexpected slide profile')
    put(2,film.tone(stock,1,profile),film.pair(profile['params']))
    require(len(edits)==7,'Overlapping JPEG slots')
    return edits


def paint():
    layout=ui.geometry()
    keys=[f'{p}-{k}' for p in ('film','armed') for k in ('0-0','4-0','4-4')]
    keys+=['film-dng','film-blocked']
    for k in keys:
        layout[k]['layers']=[x for x in layout[k]['layers'] if not x['name'].startswith('row')]
    blocks=ui.compile_layers(layout,[keys,*ui.PAGES[1:]])

    # Reuse the verified renderer and other callbacks. Keep the reference
    # assembler inputs intact so the Performance Edition stays reproducible.
    src=ui.SOURCE.read_text()
    head,stats=src.split('.org 0x2acdc-BASE')
    stats,tail=stats.split('.org 0x2c660-BASE')
    wb=tail.split('\nwb:\n')[1]
    rows=(SRC/'collection_rows.s').read_text()
    labels=[]
    for name,space,_,_,_ in LOOKS:
        labels.extend((name,'B&W' if name in ('Tri-X 400','Double-X 5222') else SPACES[space]))
    names=list(dict.fromkeys(labels))
    rows+=''.join(f'    .word BASE+str{names.index(s)}-start\n' for s in labels)
    rows+=''.join(f'str{i}: .asciz "{s}"\n' for i,s in enumerate(names))
    rows+='.align 2\nrows_end:\n'
    stats=stats.replace('.org 0x2c2fc-BASE',rows+'.org 0x2c2fc-BASE')
    src=head+'.org 0x2acdc-BASE'+stats+'.org 0x2c660-BASE\nwb:\n'+wb
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'collection.s'
        f.write_text(src)
        asm=ui.edition.a.m8_asm
        code=asm.assemble(str(f))
        symbols={k:0x29320+v for k,v in asm.symbols(str(f)).items()}
    spans=[(symbols[a],symbols[b]) for a,b in [('start','entry_end'),('film','row_end'),('strings','rows_end'),
            ('blank','stats_end'),('draw','draw_end'),('wb','select_end')]]
    return blocks,code,symbols,spans


def selector():
    asm=ui.edition.a.m8_asm
    src=str(SRC/'collection_keys.s')
    code=asm.assemble(src)
    sym=asm.symbols(src)
    require(len(RECIPES)==6 and sym['selected']==0x150 and sym['recipes']==0xac and
            code[0x2a4:]==bytes.fromhex('acb00200'),'Selector address mismatch')
    edits={0x2b000+sym[k]:code[sym[k]:sym[k]+(64 if k=='navigate' else 4)]
           for k in ('blocked','raw_only','lookup','count','navigate','commit','guard','store_table')}
    edits[0x2b0ac]=b''.join(bytes((*r,0)) for r in RECIPES)
    return edits


def audit(release, candidate):
    """Independently compare the complete file against Performance Edition 2."""
    restored=bytearray(candidate)
    delta=lut.wad(release)['PXA'][0]-0x20000
    allowed=ui.SLOTS+[(v+0x48,v+0x50) for v in ui.VTS.values()]
    allowed+=[(a,a+4) for a in (0x2b008,0x2b04c,0x2b068,0x2b088,0x2b16c,0x2b1b0,0x2b2a4)]
    allowed.append((0x2b110,0x2b150))
    for a,b in allowed:
        restored[delta+a:delta+b]=release[delta+a:delta+b]
    g=gamma(release)
    for start,stride,indices in ((0x1d0,36,(9,10)),(0x410,2048,(8,9,14))):
        for index in indices:
            a=g+start+index*stride
            restored[a:a+stride]=release[a:a+stride]
    require(bytes(restored)==release,'Unexpected changes outside selector, display and JPEG tables')


def build():
    release=ui.verify()
    base=ui.edition.OUTPUT.read_bytes()
    require(sha(base)==ui.edition.DIGEST and sha(release)==ui.DIGEST,'Wrong Performance build')
    # Reserve the former paint gap for six recipe records.
    slots=[p for p in ui.SLOTS if p[0]!=0x2b0ac]
    painted,meta=ui.pack_pages(base,*paint(),slots)
    data=bytearray(painted)
    delta=lut.wad(base)['PXA'][0]-0x20000
    for addr,value in selector().items():
        start=delta+addr
        require(data[start:start+len(value)]==base[start:start+len(value)],'Paint overlap')
        data[start:start+len(value)]=value
    for off,value in tables(base).items():
        require(gamma(base)<=off<off+len(value)<=gamma(base)+31760,'Outside GAMMA')
        data[off:off+len(value)]=value
    data=bytes(data)
    require(len(data)==len(base),'Firmware size')
    audit(release,data)
    meta.update(image=sha(data),bytes=len(data),base=ui.DIGEST,recipes=RECIPES,
                status=STATUS,changed_bytes=sum(a!=b for a,b in zip(data,release)))
    return data,meta


def verify():
    data,meta=build()
    require(sha(data)==DIGEST and data==OUTPUT.read_bytes() and
            json.dumps(meta,indent=2)+'\n'==OUTPUT.with_suffix('.json').read_text(),'Collection mismatch')
    return data


if __name__=='__main__':
    data,meta=build()
    require(sha(data)==DIGEST,'Collection digest mismatch')
    for f,b in [(OUTPUT,data),(OUTPUT.with_suffix('.json'),(json.dumps(meta,indent=2)+'\n').encode())]:
        if not f.exists():
            with f.open('xb') as out:
                out.write(b)
    print(sha(verify()),OUTPUT,STATUS)
