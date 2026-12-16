"""Run both camera gain routines with the GNU BF561 instruction simulator."""
import os
from pathlib import Path
from sources import SRC
import random
import re
from struct import pack_into
import subprocess
from tempfile import TemporaryDirectory
import awb_build as a
from atelier import require

def execute(tmp, tools, code, cases):
    sim=tools/'run'
    image=bytearray(0x10010+0x240*len(cases))
    image[0x1e0c:0x224a]=code[0x1e0c:0x224a]
    harness=(tmp/'awb_sim.bin').read_bytes()
    image[:len(harness)]=harness
    pack_into('<I',image,0x10000,len(cases))
    for i,(cal,axis,point,group,count,weight,tag) in enumerate(cases):
        pos=0x10010+0x240*i
        for offset,fmt,values in [(10,'8H',cal),(0x204,'4i',axis),(0x1dc,'2i',point),
            (0x1cc,'2i',group),(0x170,'H',[count]),(0x1c8,'i',[weight]),(0x220,'HHI',tag)]:
            pack_into('<'+fmt,image,pos+offset,*values)
    raw=tmp/'ram.bin'
    elf=tmp/'case.elf'
    raw.write_bytes(image)
    subprocess.run([tools/'objcopy','-I','binary','-O','elf32-bfin','-B','bfin',
                    '--change-section-address','.data=0x20000','--set-start','0x20000',raw,elf],check=True)
    run=subprocess.run([sim,'--model','bf561','--memory-region','0,0x4000000',elf],
                       capture_output=True,text=True,timeout=45)
    log=run.stdout+run.stderr
    nums=[int(n,16) for n in re.findall(r'= 0x([0-9a-fA-F]+)',log)]
    require(run.returncode==0 and len(nums)==11*len(cases),log[:360]+log[-220:])
    rows=[nums[i:i+11] for i in range(0,len(nums),11)]
    for row in rows:
        require(row[5:]==[4,5,6,7,7,0x1fffff0],str(row))
    return [row[:5] for row in rows]

def assemble(tmp,tools):
    for name in ['awb_sim','awb_gain']:
        obj=tmp/(name+'.o')
        subprocess.run([tools/'as-new','-mcpu=bf561','-o',obj,SRC/(name+'.s')],check=True)
        subprocess.run([tools/'objcopy','-j','.text','-O','binary',obj,tmp/(name+'.bin')],check=True)
    require((tmp/'awb_gain.bin').read_bytes()[0x2b2:0x3da]==a.dsp_code(),'DSP assembly mismatch')

def trials():
    randomizer=random.Random(2014)
    rand=randomizer.randint
    for i in range(320):
        cal=[rand(1600,4400),rand(3900,4200),rand(1600,4400),rand(3900,4200),
             rand(1600,4400),rand(3900,4200),rand(1600,4400),rand(3900,4200)]
        axis=[]
        point=[]
        for j in (0,2):
            lo=rand(1000,2100)
            hi=lo+rand(600,2500)
            axis.extend([lo,hi] if rand(0,1) else [hi,lo])
            point.append(rand(lo,hi))
        group=[v+rand(-450,450) for v in point]
        for kind,mode,marker,count,weight in [
            (2,0,0,72,50),(2,0x411,0x384d5441,36,1),(2,0x412,0x384d5441,1,0),
            (2,0x411,0x384d5441,35,1),(2,0x411,0x384d5441,120,0),
            (2,0x412,0x384d5442,72,50),(2,0x413,0x384d5441,72,50),
            (i%2+3,0x411,0x384d5441,72,50)]:
            yield cal,axis,point,group,count,weight,(kind,mode,marker)

def compare(cases,stock,new):
    changes=[0]*8
    for i,(case,before,after) in enumerate(zip(cases,stock,new)):
        cal,axis,point,group,_,_,_=case
        mode=i%8
        if mode not in (1,2):
            require(before==after,f'Unexpected change at {i}: {before} {after}')
            continue
        ratios=[]
        for j,raw in enumerate(before[3:]):
            q0=(cal[2*j]<<13)//(cal[1]+cal[3])
            q1=(cal[4+2*j]<<13)//(cal[5]+cal[7])
            slope=int(4*(q1-q0)/(axis[2*j]-axis[2*j+1]))
            require(raw==4*q0+(point[j]-axis[2*j+1])*slope,'Stock model mismatch')
            if mode==1:
                delta=((group[j]-point[j])*slope+2)>>2
            else:
                end=(min,max)[j](q0,q1)
                delta=(end*4-raw+4)>>3
            limit=raw//32 if 4352<=raw<=15872 else 0
            ratios.append(raw+min(limit,max(-limit,delta)))
        base=max(16384,*ratios)
        want=[(base<<14)//ratios[0],base,(base<<14)//ratios[1],*ratios]
        require(want==after,f'Gain mismatch {i} {want} {after}')
        changes[mode]+=before!=after
    require(min(changes[1:3])>0,'No WB effect')
    print(f'{len(cases)} matched. Natural changed {changes[1]}, Ambient changed {changes[2]} of {len(cases)//8} each.')

if __name__=='__main__':
    tools=Path(os.environ.get('BFIN_TOOLS',a.ROOT/'.local/bfkit/bin'))
    original=a.dsp_block(a.film.verify())[1]
    changed=a.dsp_block(a.build()[0])[1]
    with TemporaryDirectory() as folder:
        tmp=Path(folder)
        assemble(tmp,tools)
        cases=list(trials())
        compare(cases,execute(tmp,tools,original,cases),execute(tmp,tools,changed,cases))
