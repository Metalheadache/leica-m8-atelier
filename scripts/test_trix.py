"""Validate selector, ARM requests and BF561 table selection including the old failure."""
import os
from pathlib import Path
from sources import SRC
import re
import struct
import subprocess
import tempfile
import unittest
import numpy as np
import trix_fix as fix
from atelier import gamma, lut
import test_film_page as t
a=fix.awb
tools=Path(os.environ.get('BFIN_TOOLS',a.ROOT/'.local/bfkit/bin'))

def jobs(image):
    c=t.Camera(a.film.d.pxa_of(image),t.gui.gui_lumps(image))
    c.e.real+=[a.EXTRA]
    for mode in range(1,6):
        for recipe in range(4):
            c.setup(1,0,mode)
            c.open()
            for _ in range(recipe): c.key('d')
            c.key('s')
            c.open()
            assert c.e.u32(t.D+0xb0)==t.TAG+recipe
            c.key('m')
            c.job()
            yield mode,recipe,bytes(c.e.read(t.em.SCRATCH,78))

def dsp(image,requests,*,probe=None,fields=2):
    mem=bytearray(0x60000)
    off,n=lut.wad(image)['BF']
    for core,addr,size,flags,block in a.bf_split.blocks(image[off:off+n]):
        if core=='A' and not flags and addr in (0xfeb0e500,0xfeb14100):
            pos=addr-0xfeb00000
            mem[pos:pos+size]=block
    struct.pack_into('<I',mem,0x20000,len(requests))
    for i,(stage,job) in enumerate(requests):
        struct.pack_into('<i78s',mem,0x20004+84*i,stage,job)
    g=gamma(image)
    mem[0x40000:0x40000+31760]=image[g:g+31760]
    with tempfile.TemporaryDirectory() as temp:
        def run(*args):
            return subprocess.run(args,cwd=temp,check=True,timeout=15,capture_output=True,text=True)
        run(tools/'as-new','-mcpu=bf561','-o','probe.o',probe or SRC/'trix_sim.s')
        run(tools/'objcopy','-j','.text','-O','binary','probe.o','probe.bin')
        harness=Path(temp,'probe.bin').read_bytes()
        mem[:len(harness)]=harness
        mem[0x16a0a:0x16a0c]=harness[0x200:0x202]
        mem[0x15310:0x15312]=harness[0x204:0x206]
        mem[0x15358:0x1535c]=harness[0x208:0x20c]
        Path(temp,'mem.bin').write_bytes(mem)
        run(tools/'objcopy','-I','binary','-O','elf32-bfin','-B','bfin','--change-section-address',
            '.data=0x20000','--set-start','0x20000','mem.bin','probe.elf')
        proc=run(tools/'run','--model','bf561','--memory-region','0,0x4000000','--memory-region','0xff800000,0x10000','probe.elf')
        nums=[int(v,16)-0x60000 for v in re.findall(r'= 0x([0-9a-fA-F]+)',proc.stdout+proc.stderr)]
        if probe is not None:
            assert len(nums)==len(requests)*fields
            return [tuple(v+0x60000 for v in nums[i:i+fields]) for i in range(0,len(nums),fields)]
        assert len(nums)==len(requests)*2
        return list(zip(nums[::2],nums[1::2]))

class TestTriX(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=fix.build()[0]
        cls.old=a.OUTPUT.read_bytes()
        cls.jobs=list(jobs(cls.data))

    def test_recipe(self):
        self.assertEqual([i for i,(x,y) in enumerate(zip(self.data,self.old)) if x!=y],[0x38ab5,0x38ab6])
        for _,recipe,job in self.jobs:
            self.assertEqual(tuple(struct.unpack_from('<H',job,k)[0] for k in (0x14,0x1a,0x1c)),
                             ((1,2,2),(2,2,2),(0,2,2),(1,3,0))[recipe])

    @unittest.skipUnless((tools/'run').exists(),'GNU BF561 simulator required')
    def test_pointers(self):
        for image,rows,last in [(self.old,list(jobs(self.old)),(5,8)),(self.data,self.jobs,(8,5))]:
            batch=[(stage,job) for _,_,job in rows for stage in (-1,0)]
            ptrs=dsp(image,batch)
            for (_,recipe,_),(curve,pair) in zip([x for x in rows for _ in range(2)],ptrs):
                c,m=((7,7),(12,12),(2,2),last)[recipe]
                self.assertEqual((curve,pair),(0x410+2048*c,0x1d0+36*m))
                mats=np.frombuffer(image,dtype='<i2',offset=gamma(image)+pair,count=18).reshape(2,3,3)
                self.assertEqual(bool(np.all(mats==mats[:,:1])),recipe==3 and image is self.data)
