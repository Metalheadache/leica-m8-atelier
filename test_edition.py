"""Run the combined Performance Edition ARM changes with hardware I/O stubbed."""
from unittest.mock import patch
from pathlib import Path
import unittest
from struct import unpack_from
import numpy as np
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM
from unicorn.arm_const import (UC_ARM_REG_PC,UC_ARM_REG_SP,UC_ARM_REG_R4,UC_ARM_REG_R6,
    UC_ARM_REG_R7,UC_ARM_REG_R10,UC_ARM_REG_LR,UC_ARM_REG_CPSR,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)
import edition as ed
import test_film_page as t
import test_trix as tri
import test_performance as perf
from atelier import gamma

MODE=0x1531fc
ONCE=MODE+8
RAW=0x51524157
PREF=t.S+0x6a
CTX=0x4100000
JOB=CTX+0x30000
ENC=CTX+0x40000
CLOCK=0xb4764
TIMER=0x2c608

class Edition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image,_=ed.build()
        cls.sym=ed.assembly()[1]
        cls.pxa=ed.d.pxa_of(cls.image)
        cls.old=ed.d.pxa_of(ed.fix.OUTPUT.read_bytes())
        cls.fonts=t.gui.gui_lumps(cls.image)
        cls.blank=t.em.make_eeprom(cls.old,0,1)

    def setUp(self):
        with patch.object(t.em,'make_eeprom',return_value=self.blank):
            c=self.c=t.Camera(self.pxa,self.fonts)
        self.e=e=c.e
        e.real+=list(ed.REGIONS)+[ed.a.EXTRA,(0x2105c,0x210b4),(0x33b2c,0x33b4c),
            (0x33f34,0x33ffc),(0x34264,0x3429c),(0xcea20,0xcea34),(0x75644,0x75784)]+t.em.REAL
        e.stubs.update(t.em.STUBS)
        e.stubs[CLOCK]=lambda *_:self.now
        e.stubs[0x8bd10]=lambda e,x,y,z:self.timers.append((x,y,z))
        e.stubs[0x43b64]=lambda *_:self.timers.append('stock')
        def save(e,device,buf,n):
            self.assertEqual((buf,n),(t.S,0x400))
            self.saved=e.read(buf,n)
            return 0
        e.stubs[0x36244]=save
        self.timers=[]
        self.now=1000
        e.uc.mem_map(CTX,0x50000)
        c.setup(4,0,1)

    def reboot(self):
        self.c.call(0x2105c,t.S)
        self.load(self.saved)

    def load(self,saved):
        self.e.eeprom=saved
        self.e.uc.mem_write(t.S,bytes(1024))
        self.e.uc.mem_write(MODE,bytes(16))
        self.c.call(0x21848,t.S)

    def tap(self,ms):
        self.now=ms&0xffffffff
        self.c.call(0x44e30,t.A,ord('u'))

    def double(self):
        self.tap(self.now+1000)
        self.tap(self.now+175)

    def run_code(self,lo,hi):
        e=self.e
        e.err=None
        e.uc.reg_write(UC_ARM_REG_SP,t.em.STACK+0xf000)
        e.uc.emu_start(lo,hi,count=500)
        self.assertIsNone(e.err)
        self.assertEqual(e.uc.reg_read(UC_ARM_REG_PC),hi)
        self.assertEqual(e.uc.reg_read(UC_ARM_REG_SP),t.em.STACK+0xf000)

    def capture(self):
        e=self.e
        e.w32(CTX+0x17e30,JOB)
        e.w32(ENC+0x416c,JOB+4)
        for off in (0x14c,0x150,0x154):e.w32(JOB+off,2)
        for reg,v in [(UC_ARM_REG_R10,CTX),(UC_ARM_REG_R4,0x17e30),(UC_ARM_REG_R6,1),(UC_ARM_REG_R7,2)]:
            e.uc.reg_write(reg,v)
        self.run_code(0x33b2c,0x33b4c)
        self.run_code(0x33f34,0x33ffc)
        return (e.uc.reg_read(UC_ARM_REG_LR),self.c.call(0xcea20,ENC),
                *[e.u32(JOB+off) for off in (0x14c,0x150,0x154)])

    def test_modes(self):
        e=self.e
        for mode in range(6):
            self.c.setup(4,0,mode)
            self.double()
            self.assertEqual(e.u32(ONCE),RAW if mode==1 else 0)
            if mode==1:
                self.c.call(TIMER,t.A,0)
                self.assertEqual(self.capture(),(5,98,0,2,0))
            result=self.capture()
            self.assertEqual(result,(mode,94 if mode in (2,4) else 98,
                2 if mode==0 else 0,0 if mode in (0,3,4) else 2,0 if mode==5 else 2))

    def test_persistence(self):
        c,e=self.c,self.e
        for recipe in range(4):
            for mode in range(3):
                c.setup(2,(recipe+1)%4 if recipe!=2 else 1,1)
                e.w32(MODE,0)
                before=c.settings()[0x1c:0x15c]
                c.open()
                for _ in range(5):
                    if e.u32(t.D+0xb0)==t.TAG+recipe:break
                    c.key('d')
                self.assertEqual(e.u32(t.D+0xb0),t.TAG+recipe)
                c.key('s')
                c.open()
                c.key('i')
                for _ in range(mode):c.key('d')
                c.key('s')
                self.assertEqual(e.u16(PREF),0xa8b0+mode if mode else 0)
                self.assertEqual(c.settings()[0x6c:0x15c],before[80:])
                self.double()
                self.assertEqual(e.u32(ONCE),RAW)
                c.key('s')
                self.reboot()
                self.assertEqual(e.u32(ONCE),0)
                self.assertEqual(e.u32(MODE),0x57420000+mode if mode else 0)
                self.assertEqual(e.u16(t.S),4)
                c.open()
                self.assertEqual(e.u32(t.D+0xb0),t.TAG+recipe)
                c.key('i')
                self.assertEqual(e.u32(t.D+0xb0),0x41574200+mode)
                c.key('m')
                self.assertEqual(self.capture(),(1,98,0,2,2))

    def test_reset(self):
        c,e=self.c,self.e
        for pad in (0xffff,0,0x8123):
            c.setup(1,0,1)
            e.w16(PREF,pad)
            c.open()
            c.key('i')
            c.key('d')
            c.key('s')
            self.reboot()
            self.assertEqual(e.u16(PREF),pad if pad==0x8123 else 0xa8b1)
            self.assertEqual(e.u32(MODE),0 if pad==0x8123 else 0x57420001)
            corrupt=bytearray(self.saved)
            corrupt[42]^=1
            self.load(bytes(corrupt))
            self.assertEqual((e.u16(t.S),e.u32(MODE)),(0,0))
            self.reboot()
            self.assertEqual(e.u32(MODE),0)

    def test_popup(self):
        e,c=self.e,self.c
        before=c.settings()
        self.tap(100)
        self.tap(900)
        self.tap(920)
        self.assertFalse(self.timers)
        self.tap(1100)
        self.assertEqual(e.u32(t.D),self.sym['vt'])
        self.assertEqual(self.timers,[(t.D+0x60,0x271e,896)])
        self.assertEqual(e.u32(ONCE),RAW)
        c.key('m')
        self.assertEqual(e.u32(ONCE),0)
        self.double()
        c.call(TIMER,t.A,0)
        self.assertEqual(e.u32(t.D),t.gui.DLG_VT)
        self.double()
        self.assertEqual(e.u32(ONCE),0)
        c.call(TIMER,t.A,0)
        c.call(TIMER,t.A,0)
        self.assertEqual(self.timers[-1],'stock')
        self.assertEqual(c.settings(),before)
        self.tap(0xffffff80)
        self.tap(20)
        self.assertEqual(e.u32(ONCE),RAW)

    def test_blocked(self):
        for off in (0x254b0,0x2548c,0x2548d):
            self.e.uc.mem_write(t.A+off,b'\x01')
            self.double()
            self.e.uc.mem_write(t.A+off,b'\0')
        self.c.setup(1,0,1,5)
        self.double()
        self.e.w32(t.A+0x254a0,t.em.SVC_MAGIC)
        self.c.setup(1,0,1)
        self.double()
        self.assertFalse(self.timers)
        self.assertEqual(self.e.u32(ONCE),0)

    def test_jpeg(self):
        # Real M8 quantizer, original factory luminance and chroma tables.
        for addr in [0xe1704,unpack_from('<I',self.pxa,0x5208c)[0]]:
            for quality in (94,97,98):
                self.e.w32(ENC+8,addr)
                self.c.call(0x75700,ENC,quality,1)
                expected=bytes(max(1,(v*2*(100-quality)+50)//100) for v in self.e.read(addr,64))
                self.assertEqual(self.e.read(ENC+32,64),expected)

    def test_startup(self):
        lo,hi=unpack_from('<II',self.pxa,0x420)
        states=[]
        for code in (self.old,self.pxa):
            uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
            uc.mem_map(0x20000,0x180000)
            uc.mem_write(0x20000,code[:0x430])
            uc.mem_write(lo-4,b'\xa5'*(hi-lo+12))
            uc.emu_start(0x20118,0x2013c,count=500000)
            self.assertEqual(uc.reg_read(UC_ARM_REG_PC),0x2013c)
            self.assertEqual(uc.mem_read(lo-4,hi-lo+12),b'\xa5'*4+bytes(hi-lo+4)+b'\xa5'*4)
            states.append([uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_CPSR)])
        self.assertEqual(states[0],states[1])

    def test_stream(self):
        # Model the producer and run the real ARM consumer. Header and final
        # partial block follow the M8's original RAW dimensions.
        raw=np.random.default_rng(2014).bytes(perf.sim.RAW_SIZE)
        for image in (ed.fix.OUTPUT.read_bytes(),self.image):
            for period in [1,3,11,44]:
                for data in (raw,raw[:2405373],raw[:11407196]):
                    w=perf.Writer(image)
                    w.e.real+=list(ed.REGIONS)
                    pos=0
                    while pos<len(data):
                        end=min(pos+127232+(108 if not pos else 0),len(data))
                        w.push(data[pos:end])
                        w.e.w32(perf.sim.RING+0x1c,end)
                        pos=end
                        if w.count%period==0:w.drain(0)
                        if w.count==149:w.drain(1)
                    w.drain(2)
                    self.assertEqual(len(w.out),len(data))
                    self.assertTrue(bytes(w.out)==data)
                    if period==1 and data is raw:
                        self.assertEqual(w.writes[0],(5,0x83000) if image is self.image else (17,0x20c000))
                        print('Edition' if image is self.image else 'Base',w.writes[0],len(w.writes),'file writes')

    def test_render(self):
        c=self.c
        self.double()
        c.draw()
        c.key('s')
        c.open()
        c.draw()
        c.key('i')
        c.draw()
        c.key('m')

    @unittest.skipUnless((tri.tools / 'run').is_file(), 'GNU BF561 simulator required')
    def test_all_tables(self):
        with patch.object(t.em,'make_eeprom',return_value=self.blank):
            jobs=list(tri.jobs(self.image))
        ptrs=tri.dsp(self.image,[(stage,job) for _,_,job in jobs for stage in (-1,0)])
        for (_,recipe,_),(curve,pair) in zip([x for x in jobs for _ in range(2)],ptrs):
            c,m=((7,7),(12,12),(2,2),(8,5))[recipe]
            self.assertEqual((curve,pair),(0x410+2048*c,0x1d0+36*m))

    def test_colour_and_gain_code_unchanged(self):
        g=gamma(self.image)
        old=ed.fix.OUTPUT.read_bytes()
        self.assertEqual(self.image[g:g+31760],old[g:g+31760])
        self.assertEqual(ed.a.dsp_block(self.image),ed.a.dsp_block(old))

    def test_armed_mode_change(self):
        self.double()
        self.c.key('s')
        self.e.w16(t.WORK+0x2c,3)
        self.assertEqual(self.capture(),(3,98,0,0,2))
        self.e.w16(t.WORK+0x2c,1)
        self.assertEqual(self.capture(),(1,98,0,2,2))
