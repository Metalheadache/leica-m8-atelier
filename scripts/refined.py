"""Experimental Refined Edition. Always derive from a verified Collection III."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import numpy as np
import collection as cl
import awb_build as aw
from atelier import gamma, lut, require, sha, encode
from sources import ROOT,SRC

OUT=cl.OUTPUT.with_name('M8-Atelier-2_014-refined.upd')
FOLDER=OUT.parent/'Refined'
TOOLS=ROOT/'.local/bfkit/bin'
DIGEST='00f16dca84b289feba540bc9bd28fc337c8196169e0d6c95d22693e8da32d5f8'

def tables(base):
    g=gamma(base)
    def pair(index):
        return np.array([lut.matrix(base,g,index+i) for i in range(2)])
    classic=pair(14)
    slide=pair(18)
    # Keep the Collection slide curve and greens. Pull blue halfway
    # towards Leica, with a lighter restraint on reds.
    slide+=np.array([.10,0,.50])[None,:,None]*(classic-slide)
    gray=np.array([.26,.60,.14]) @ classic
    mono=np.repeat(gray[:,None,:],3,axis=1)
    edits={}
    for index,matrices in ((18,slide),(20,mono)):
        edits[g+lut.MAT_OFF+18*index]=b''.join(encode(m) for m in matrices)
    # Modify the original negative/print blend before encoding to ECI.
    # A compact smooth bump in log exposure has zero slope at both ends.
    x=np.arange(2048)/2047
    standard=np.array(lut.curve(base,g,7),float)
    xx=.76*cl.double_x(x)+.24*standard
    u=np.clip(np.log2(x.clip(1e-6)/.0225)/2.5,-1,1)
    curve=255*lut.space_tools(2)[1](cl.film.linear((xx+6*(1-u*u)**2)/255))
    curve=np.where(standard==0,0,np.clip(np.rint(curve),1,254))
    curve[-1]=255
    require(np.all(np.diff(curve)>=0),'Tone reversal')
    edits[g+lut.CURVE_OFF+2048*14]=curve.astype('uint8').tobytes()
    return edits

def assemble_gain(tools=TOOLS):
    # Keep the Collection source reproducible. Patch only the estimator
    # weighting and bounds, then reassemble the complete fixed-size window.
    source=(SRC/'awb_gain.s').read_text()
    source=source.replace('    R0 = P0;\n    R1 = W[P3+2] (Z);\n    P0 = R0;',
                          '    R1 = W[P3+2] (Z);')
    source=source.replace('    R3 += 2;\n    R3 >>>= 2;', '''    R1 = W[P4+0x170] (X);
    R4 = 72;
    CC = R1 < R4;
    IF CC JUMP weak;
    R3 += 2;
    R3 >>>= 2;''').replace('    R3 += 4;', 'weak:\n    R3 += 4;')
    source=source.replace('    R2 = -R1;', '''    R2 = R7 >> 7;
    R1 = R1 - R2;
    R2 = -R1;''')
    with TemporaryDirectory() as tmp:
        src=Path(tmp)/'refined_gain.s'
        src.write_text(source)
        obj=src.with_suffix('.o')
        binary=src.with_suffix('.bin')
        subprocess.run([tools/'as-new','-mcpu=bf561','-o',obj,src],check=True)
        subprocess.run([tools/'objcopy','-j','.text','-O','binary',obj,binary],check=True)
        blob=binary.read_bytes()
        require(0x3da<=len(blob)<=0x3dc and not any(blob[0x3da:]),'Gain window')
        return blob[0x2b2:0x3da]

def build():
    base=cl.verify()
    edits=tables(base)
    bf,block=aw.dsp_block(base)
    require(block[0x20be:0x21e6]==aw.dsp_code(),'AWB base')
    edits[bf+0x20be]=assemble_gain()
    data=bytearray(base)
    spans=[]
    for off,buf in sorted(edits.items()):
        require(not spans or off>=sum(spans[-1]),'Overlap')
        spans.append([off,len(buf)])
        data[off:off+len(buf)]=buf
    image=bytes(data)
    require(len(image)==len(base) and aw.dsp_block(image)[0]==bf,'Layout')
    return image,dict(base=cl.DIGEST,image=sha(image),regions=spans,bytes=len(image),
                      status='Experimental, emulator only. Hold is a separate bench prototype.')

def verify():
    data,meta=build()
    require(sha(data)==DIGEST and data==OUT.read_bytes() and
            json.loads(OUT.with_suffix('.json').read_text())==meta,'Refined mismatch')
    return data

if __name__=='__main__':
    data,meta=build()
    print(meta,flush=True)
    require(sha(data)==DIGEST,'Unexpected Refined image')
    for path,blob in [(OUT,data),(OUT.with_suffix('.json'),(json.dumps(meta,indent=2)+'\n').encode())]:
        if not path.exists():
            with path.open('xb') as file:
                file.write(blob)
    print(sha(verify()),OUT)
