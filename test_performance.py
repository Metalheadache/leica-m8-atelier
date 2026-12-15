"""Use the camera's ARM ring writer and JPEG library. OS, clock and file I/O are simulated."""
import unittest
import struct
import numpy as np
import performance as p
import m8_savetest as sim
from m8_dngpatch import pxa_of

class TestPerformance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=p.fix.verify()

    def test_rounded_sizes(self):
        for unit,shift in [(p.NORMAL_UNIT,53),(p.EARLY_UNIT,51)]:
            for base in range(0,0x7c0001,0x40000):
                k=np.arange(base,min(base+0x40000,0x7c0001),dtype='uint64')
                self.assertTrue(np.all((k*0xfa232cf3)>>shift==k//unit))

    def test_encoder_tables(self):
        for flag in [False,True]:
            image=p.variant(self.data,huffman=flag)
            e=sim.et.Emu(pxa_of(image),real=[(0xac220,0xac3a0)],stubs={})
            for (_,counts,syms,n),table in zip(p.lab.LOC,p.lab.extract(image)):
                self.assertEqual(e.call(0xac220,counts,syms,sim.et.SCRATCH),0)
                expected=[0]*256
                for sym,length,code in p.lab.codes(table):
                    expected[sym]=(length<<16)|code
                self.assertEqual(e.read(sim.et.SCRATCH,1024),struct.pack('<256I',*expected))

    def test_stream(self):
        sample=np.random.default_rng(2014).bytes(sim.RAW_SIZE)
        self.assertEqual(len(sample),sim.RAW_SIZE)
        for early in [False,True]:
            image=p.variant(self.data,early=early)
            for period in [1,11,44]:
                w=Writer(image)
                pos=0
                for i in range(166):
                    end=min(108+(i+1)*127232,len(sample))
                    w.push(sample[pos:end])
                    pos=end
                    if (i+1)%period==0: w.drain(0)
                    if i==148: w.drain(1)
                w.drain(2)
                self.assertEqual(bytes(w.out),sample)
                if period==1:
                    self.assertEqual(w.writes[0],(5,p.EARLY_UNIT) if early else (17,p.NORMAL_UNIT))
                    print('Early' if early else 'Default','first block, bytes',w.writes[0],'calls',len(w.writes))

class Writer:
    def __init__(self,data):
        self.out=bytearray()
        self.writes=[]
        self.count=0
        def write(e,handle,ptr,n):
            assert handle==42 and 0<n<=e.u32(sim.RING+0x18)
            self.writes.append((self.count,n))
            self.out+=e.read(ptr,n)
            return n
        self.e=e=sim.et.Emu(pxa_of(data),real=[(0x3d00c,0x3d0d8),(0x3d710,0x3d834),
            (0xcab28,0xcae54)],ram=sim.RAM,stubs={0xa83d4:write,0xb4998:'mutex_lock',
            0xb49a0:'mutex_unlock',0xb48bc:sim.flag_set})
        e.uc.mem_map(0x40a00000,0x1000)
        e.w32(sim.W+0x4220,1)
        e.w32(sim.W+0x42b0,sim.RING)
        e.w32(sim.W+0x42b4,42)
        e.w32(sim.RING,0x2841d00)
        e.w32(sim.RING+8,0x7c0000)
        e.w32(sim.RING+12,0x40000)

    def push(self,data):
        e=self.e
        self.count+=1
        n=e.u32(sim.RING+0x18)+len(data)
        size=e.u32(sim.RING+8)
        assert n<=size-0x40000
        base=e.u32(sim.RING)
        off=e.u32(sim.RING+0x10)
        e.uc.mem_write(base+off,data[:size-off])
        if len(data)>size-off: e.uc.mem_write(base,data[size-off:])
        e.w32(sim.RING+0x10,(off+len(data))%size)
        e.w32(sim.RING+0x18,n)

    def drain(self,mode):
        self.e.call(0x3d710,sim.W,mode)

class TestStartup(unittest.TestCase):
    def test_zero_fill(self):
        # Simulate an unrolled RAM clear in isolation. Never patch a boot image.
        from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
        from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_PC,UC_ARM_REG_CPSR
        code=pxa_of(p.fix.OUTPUT.read_bytes())
        lo,hi=struct.unpack_from('<II',code,0x420)
        self.assertEqual((lo,hi),(0xf1bb0,0x1837e0))
        self.assertEqual((hi-lo)%8,0)
        self.assertEqual(code[0x124:0x138].hex(),'020051e10200000a040081e4020051e1fcffff9a')
        results=[]
        for unroll in (False,True):
            uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
            uc.mem_map(0x20000,0x180000)
            uc.mem_write(0x20000,code[:0x430])
            uc.mem_write(lo-4,b'\xa5'*(hi-lo+12))
            if unroll:
                # One leading word, then two stores per branch.
                uc.mem_write(0x20124,bytes.fromhex('040081e4040081e4040081e4020051e1fbffff9a'))
            uc.emu_start(0x20118,0x2013c,count=500000)
            self.assertEqual(uc.reg_read(UC_ARM_REG_PC),0x2013c)
            self.assertEqual(uc.mem_read(lo-4,hi-lo+12),b'\xa5'*4+bytes(hi-lo+4)+b'\xa5'*4)
            results.append([uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_CPSR)])
        self.assertEqual(results[0],results[1])
