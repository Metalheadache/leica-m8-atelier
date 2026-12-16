"""Compare lossless entropy re-coding on M8 originals, entirely in memory."""
import ctypes as ct
import heapq
import io
from pathlib import Path
from sources import ROOT
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image
import trix_fix as fix
from atelier import require

# Table id, ARM address of counts and symbols, number of symbols
LOC=((0,0xe16f4,0xe16e8,12),(16,0xe16bc,0xe161a,162),
     (1,0xe16d8,0xe16cc,12),(17,0xe160a,0xe1568,162))

def extract(image):
    pxa=fix.awb.film.d.pxa_of(image)
    return [pxa[c-0x20000:c-0x20000+16]+pxa[s-0x20000:s-0x20000+n] for _,c,s,n in LOC]

def codes(t):
    k=16
    code=0
    for length,count in enumerate(t[:16],1):
        code*=2
        for sym in t[k:k+count]:
            require(code<(1<<length)-1,'Oversubscribed JPEG code')
            yield sym,length,code
            code+=1
        k+=count
    require(k==len(t) and len(set(t[16:]))==k-16,'Invalid table')

def design(old,hist):
    # Give stock statistics 25% weight. Keep even rare legal symbols.
    # A dummy leaf reserves the all-ones code for padding.
    total=sum(map(int,hist))
    for floor in range(0,1300,5):
        heap=[(max(floor,int(hist[s])+round(total/3/(1<<l)),1),[s]) for s,l,_ in codes(old)]
        heap.append((0,[256]))
        heapq.heapify(heap)
        lengths=[0]*257
        while len(heap)>1:
            a,x=heapq.heappop(heap)
            b,y=heapq.heappop(heap)
            for v in x+y: lengths[v]+=1
            heapq.heappush(heap,(a+b,x+y))
        if max(lengths)<=16:
            syms=sorted(old[16:], key=lambda s:(lengths[s],s))
            return bytes(sum(lengths[s]==n for s in syms) for n in range(1,17))+bytes(syms)
    raise ValueError('Length limit')

def load_backend(tmp):
    path=Path(tmp)/'scan.so'
    subprocess.run(['clang','-O3','-Wall','-Wextra','-shared','-fPIC',ROOT / 'jpeg_scan.c','-o',path],check=True)
    fn=ct.CDLL(str(path)).transcode
    fn.argtypes=[ct.c_char_p,ct.c_int,ct.c_int,ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_int]
    fn.restype=ct.c_int
    return fn

def recode(fn,data,old,new):
    # Select the main JPEG by walking segments, skipping EXIF including the thumbnail.
    header=bytearray(data)
    i=2
    require(data[:2]==b'\xff\xd8' and data[-2:]==b'\xff\xd9','Invalid file')
    found=set()
    count=0
    while i<len(data)-2:
        require(data[i]==255,'Invalid marker')
        kind=data[i+1]
        end=i+2+int.from_bytes(data[i+2:i+4],'big')
        require(i+4<=end<=len(data)-2,'Segment bounds')
        seg=data[i+4:end]
        if kind==0xc4:
            n=[v[0] for v in LOC].index(seg[0])
            require(seg[1:]==old[n] and n not in found,'Unexpected DHT')
            found.add(n)
            header[i+5:end]=new[n]
        elif kind==0xc0:
            require(seg[0]==8 and seg[5:]==bytes.fromhex('03012100021101031101'),'Expected M8 4:2:2')
            count=((int.from_bytes(seg[1:3],'big')+7)//8)*((int.from_bytes(seg[3:5],'big')+15)//16)
        elif kind==0xda:
            require(seg==bytes.fromhex('03010002110311003f00'),'Scan layout')
            break
        i=end
    require(len(found)==4 and count and kind==0xda,'Incomplete header')
    scan=data[end:-2]
    require(scan.count(b'\xff')==scan.count(b'\xff\x00'),'Restart marker or additional scan')
    src=scan.replace(b'\xff\x00',b'\xff')
    decode=np.zeros((4,65536),dtype='uint32')
    encode=np.zeros((4,256),dtype='uint32')
    hist=np.zeros_like(encode)
    for i,(t,u) in enumerate(zip(old,new)):
        require(sorted(t[16:])==sorted(u[16:]),'Missing symbol')
        for s,l,c in codes(t):
            decode[i,c<<(16-l):(c+1)<<(16-l)]=(l<<8)|s
        for s,l,c in codes(u):
            encode[i,s]=(l<<16)|c
    dest=np.empty(len(data)*3,dtype='uint8')
    size=fn(src,len(src),count,decode.ctypes.data,encode.ctypes.data,hist.ctypes.data,dest.ctypes.data,len(dest))
    require(size>0,f'Bad scan at C line {-size}')
    return bytes(header[:end])+dest[:size].tobytes()+data[-2:],hist

def validate(fn,data,old,new):
    result,hist=recode(fn,data,old,new)
    back,_=recode(fn,result,new,old)
    require(back==data,'Failed bitwise recovery')
    with Image.open(io.BytesIO(data)) as before,Image.open(io.BytesIO(result)) as after:
        require(before.quantization==after.quantization and before.tobytes()==after.tobytes(),'Pixel mismatch')
    return len(result)

if __name__=='__main__':
    root=Path(sys.argv[1])
    old=extract(fix.verify())
    with tempfile.TemporaryDirectory() as tmp:
        fn=load_backend(tmp)
        photos=[(f,f.read_bytes()) for f in sorted(root.glob('*.JPG')) if not f.name.startswith('.')]
        stats=[]
        for f,data in photos:
            result,hist=recode(fn,data,old,old)
            require(data==result,'Identity check failed')
            stats.append(hist)
        require(len(stats)>=2,'Need multiple photos')
        total=np.sum(stats,axis=0)
        make=lambda counts:[design(t,h) for t,h in zip(old,counts)]
        candidate=make(total)
        for (f,data),hist in zip(photos,stats):
            size=validate(fn,data,old,candidate)
            other=validate(fn,data,old,make(total-hist))
            print(f.name,len(data),size,round(100-100*size/len(data),2),'held out',other,flush=True)
        # Keep only the candidate code lengths and symbol ordering.
        (fix.OUTPUT.parent/'jpeg-candidate.hex').write_text(''.join(v.hex()+'\n' for v in candidate))
