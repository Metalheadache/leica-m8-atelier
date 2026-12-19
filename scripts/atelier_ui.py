"""Build Performance Edition 2 with six redesigned LCD screens."""
import json
from sources import ROOT, SRC
from struct import pack, unpack_from
import edition
from atelier import require, sha, lut

VERSION = 'v2.014-atelier.2'
OUTPUT = ROOT/'build/M8-Atelier-2_014-performance-2.upd'
STATUS = 'Tested on a Leica M8 and working well.'
SOURCE = SRC/'atelier_ui.s'
GEOMETRY = 'b9ef4cf5059f4b6f79aaf32e355bfc59ba3ff1cabfbcfc64a3e75f14a4fc91f2'
DIGEST = '4395f65e9f9e822c957471533c17d26d54d4c9ab4561201711a11e469267346c'
PALETTE = ['#000000','#202420','#383c38','#888c88','#b8bcb8','#f8fcf8','#d8dcd8','#404440','#e00410']
# Native paint slots only. Skip all pool words referenced by retained code.
# 2a4c0 is unused UDF padding after the existing buffer status patch.
SLOTS = [(0x29320,0x293dc),(0x2a4c0,0x2a75c),(0x2acdc,0x2aea0),(0x2aef8,0x2afac),
         (0x2b0ac,0x2b0e0),(0x2b2b4,0x2b338),(0x2b350,0x2b460),(0x2b464,0x2b4b0),
         (0x2b4b8,0x2b670),(0x2b6bc,0x2b6e8),(0x2bc0c,0x2bde8),(0x2c118,0x2c1c4),
         (0x2c1dc,0x2c220),(0x2c228,0x2c2f4),(0x2c2fc,0x2c44c),(0x2c660,0x2c7b0),
         (0x2c8d8,0x2c9f4)]
VTS = dict(film=0x2b23c,wb=0x2bbb4,stats=0x2aea0,ev=0x2c828,iso=0x2c880,raw=0x292c4)
OLD = [(0x2b350,0x2b4b8),(0x2bc0c,0x2bc78),(0x2acdc,0x2ad3c),
       (0x2c2fc,0x2c660),(0x2c2fc,0x2c118),(0x2931c,0x29320)]
PAGES = [
    [f'{p}-{a}-{b}' for p in ('film','armed') for a in range(5) for b in range(4+(a==4))]
    + ['film-dng','film-blocked'],
    [f'{p}-{a}-{b}' for p in ('wb','temp') for a in range(3) for b in range(3)],
    [f'stats-{i}' for i in range(7)], [f'ev-{i:02d}' for i in range(20)],
    [f'iso-{i}' for i in range(7)], ['raw-off','raw-on']]
LIVE = {'row0.value','row2.value','row3.value'}
# Reference glyph masks end two scanlines earlier on f and j. Trim only
# these fixed labels with native 1x2 fills. Never touch the font resources.
TRIMS = {'Adjust':[(68,235)],'Quick RAW off':[(181,93),(187,93)],
         'Half':[(309,75)],'Almost full':[(289,75)]}

def geometry():
    data=(ROOT/'ui/screens.json').read_bytes()
    require(sha(data)==GEOMETRY,'Expected the supplied Direction B layout')
    source=json.loads(data)
    layout=source['states']
    for state in layout.values():
        state['layers']=[source['layers'][i] for i in state['layers']]
    require(set(layout)==set(sum(PAGES,[])),'State list mismatch')
    return layout

def compile_layers(layout, pages=PAGES):
    # Group primitives by the states that draw them. One enable word per state.
    # Preserve drawing order where shapes intersect, e.g. pointer over ticks.
    blocks={}
    for page,keys in enumerate(pages):
        hits={}
        for index,key in enumerate(keys):
            for l in layout[key]['layers']:
                if l['name']=='ground' or (page==2 and l['name'] in LIVE):
                    continue
                x,y=l['x'],l['y']
                col=PALETTE.index(l['fill']) | ((x>>8)<<4)
                require(0<=x<320 and 0<=y<240,'Bad coordinates')
                if l['type']=='rect':
                    require(x+l['w']<=320 and y+l['h']<=240,'Offscreen rect')
                    cmd=bytes([col|((l['w']>>8)<<5),x&255,y,l['w']&255,l['h']])
                    token=None
                else:
                    require(l['font'] in (3,4),'Font')
                    cmd=bytes([col|128|((l['font']-3)<<6),x&255,y])
                    token='str:'+l['text']
                    blocks[token]=l['text'].encode()+b'\0'
                hits[(cmd,token)]=hits.get((cmd,token),0)|(1<<index)
                for tx,ty in TRIMS.get(l.get('text'),()):
                    require(x<=tx<x+l['w'] and y<=ty<y+26,'Unexpected glyph position')
                    trim=(bytes([(tx>>8)<<4,tx&255,ty,1,2]),None)
                    hits[trim]=hits.get(trim,0)|(1<<index)
        groups={}
        for pair,visible in hits.items():
            groups.setdefault(visible,[]).append(pair)
        require(len(groups)<=32,'Too many groups')
        masks=[sum(((vis>>i)&1)<<j for j,vis in enumerate(groups)) for i in range(len(keys))]
        blocks[f'masks{page}']=pack('<'+'I'*len(keys),*masks)
        blocks[f'page{page}']=list(groups.values())
    return blocks

def build():
    base=edition.verify()
    require(sha(base)==edition.DIGEST,'Wrong Performance Edition')
    pxa=edition.d.pxa_of(base)
    require(pxa[0xa4c0:0xa75c]==edition.d.UDF*167,'Unexpected buffer padding')
    layout=geometry()
    blocks=compile_layers(layout)
    code=edition.a.m8_asm.assemble(str(SOURCE))
    syms={k:0x29320+v for k,v in edition.a.m8_asm.symbols(str(SOURCE)).items()}
    spans=[(syms[a],syms[b]) for a,b in [('start','entry_end'),('blank','stats_end'),
          ('draw','draw_end'),('film','select_end')]]
    result,metrics=pack_pages(base,blocks,code,syms,spans,SLOTS)
    require(sha(result)==DIGEST,'Image differs from the verified Performance Edition firmware')
    return result,dict(base=sha(base),image=sha(result),design=GEOMETRY,asm=sha(SOURCE.read_bytes()),
        **metrics,status=STATUS,version=VERSION,bytes=len(result))


def pack_pages(base,blocks,code,syms,spans,slots):
    """Pack the specified UI variant into its bounded paint regions."""
    pxa=edition.d.pxa_of(base)
    ends=dict(spans)
    free={a:ends.get(a,a) for a,b in slots}
    require(set(ends)<=set(free) and all(free[a]<=b for a,b in slots),'ARM overflow')
    def size(v):
        return len(v) if isinstance(v,bytes) else 1+sum(1+5*len(g) for g in v)
    addresses={}
    for k,v in sorted(blocks.items(),key=lambda kv:-size(kv[1])):
        n=size(v)
        choices=[]
        for a,b in slots:
            loc=free[a]
            if k.startswith('masks'):loc=(loc+3)&~3
            if loc+n<=b:choices.append((b-loc-n,a,loc))
        require(bool(choices),f'No space for {k}, {n} bytes')
        _,a,loc=min(choices)
        addresses[k]=loc
        free[a]=loc+n
    for i in range(6):
        for val,name in [(0xfa110000,'masks'),(0xfa220000,'page')]:
            old=pack('<I',val+i)
            require(code.count(old)==1,'Unexpected pool')
            code=code.replace(old,pack('<I',addresses[name+str(i)]))
    delta=lut.wad(base)['PXA'][0]-0x20000
    output=bytearray(base)
    edits={}
    def write(loc,data):
        require(all(loc+len(data)<=p or loc>=p+n for p,n in edits.items()),'Overlap')
        edits[loc]=len(data)
        output[delta+loc:delta+loc+len(data)]=data
    for lo,hi in spans:
        write(lo,code[lo-0x29320:hi-0x29320])
    for k,v in blocks.items():
        if isinstance(v,list):
            data=bytearray()
            for group in v:
                data.append(len(group))
                for cmd,token in group:
                    data+=cmd
                    if token:data+=pack('<H',addresses[token]-0x20000)
            v=data+b'\0'
        write(addresses[k],v)
    for (page,vt),pair in zip(VTS.items(),OLD):
        require(unpack_from('<II',pxa,vt+0x48-0x20000)==pair,'Wrong paint callbacks')
        write(vt+0x48,pack('<II',syms['blank'],syms[page]))
    allowed=slots+[(vt+0x48,vt+0x50) for vt in VTS.values()]
    require(all(any(a<=p and p+n<=b for a,b in allowed) for p,n in edits.items()),'Outside UI')
    result=bytes(output)
    require(len(result)==len(base),'Size changed')
    return result,dict(data_bytes=sum(map(size,blocks.values())),code_bytes=sum(b-a for a,b in spans),
                       changed_bytes=sum(a!=b for a,b in zip(result,base)))

def verify():
    data,meta=build()
    require(OUTPUT.read_bytes()==data and
            json.loads(OUTPUT.with_suffix('.json').read_text())==meta,'UI build readback mismatch')
    return data

if __name__=='__main__':
    data,meta=build()
    for path,content in [(OUTPUT,data),(OUTPUT.with_suffix('.json'),(json.dumps(meta,indent=2)+'\n').encode())]:
        if not path.exists():
            with path.open('xb') as f:
                f.write(content)
    print(sha(verify()),OUTPUT)
