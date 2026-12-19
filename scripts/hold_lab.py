"""Exercise the saved Hold firmware at both ends of the review request."""
import awb_hold as h
from struct import pack
from unittest.mock import patch
import unittest
from unicorn.arm_const import UC_ARM_REG_R10,UC_ARM_REG_R11,UC_ARM_REG_R9
import test_awb
from screens import X,t
from pathlib import Path
from tempfile import TemporaryDirectory
import test_trix as tri

LAST=0x153208
HELD=LAST+4


class Hold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image=h.verify()
        with patch.object(X.ed,'build',return_value=(image,{})):
            X.Edition.setUpClass()
        cls.pxa=X.ed.d.pxa_of(image)
        h.FOLDER.mkdir(exist_ok=True)

    def setUp(self):
        self.o=o=X.Edition()
        o.pxa=self.pxa
        with patch.object(t.em,'UC_HOOK_CODE',t.em.UC_HOOK_BLOCK):
            o.setUp()
        self.cam=c=o.c
        self.e=e=c.e
        e.real+=h.REGIONS+[(0x21000,0x21a00),(0x3b544,0x3b558),(0x908d8,0x908f4),
                         (0x3b564,0x3b5cc)]
        e.w16(t.WORK+0x24,0)
        e.w32(X.MODE,0x57420001)
        e.w32(LAST,0)
        e.w32(HELD,0)

    def open(self):
        self.cam.open()
        self.cam.key('i')

    def reply(self,red=26800,green=16384,blue=22000,kind=2):
        # Feed the native unpacker the response bytes at the stack offsets
        # it reads. This emulates a successful transport, not the link itself.
        e=self.e
        fp=t.em.STACK+0xe000
        e.uc.mem_write(fp-0x63,pack('<4H',5200,red,green,blue))
        e.w32(X.JOB+0x21c,kind)
        e.w32(X.JOB+0x26c,0)
        for reg,value in [(UC_ARM_REG_R11,fp),(UC_ARM_REG_R10,X.JOB),(UC_ARM_REG_R9,X.CTX)]:
            e.uc.reg_write(reg,value)
        self.o.run_code(0x3b564,0x3b5cc)
        self.assertEqual(bytes(e.read(X.JOB+0xd0,24)),pack('<6I',green,red,green,green,green,blue))

    def send(self,kind=2):
        data=pack('<H',kind)+bytes(range(76))
        return test_awb.TestAWB.send(self,data)

    def test_hold(self):
        c,e=self.cam,self.e
        self.reply()
        self.assertEqual(e.u32(LAST),26800+(22000<<16))
        self.open()
        original=c.settings()
        c.key('r')
        self.assertEqual(e.u32(HELD),e.u32(LAST))
        c.key('m')
        expected=pack('<4H',4,26800,16384,22000)+bytes(range(6,76))
        self.assertEqual(self.send(),expected)
        self.reply(20500,16384,32000)
        self.assertEqual(self.send(),expected)
        self.assertEqual(original,c.settings())
        self.open()
        c.key('r')
        self.assertEqual(e.u32(HELD),0)
        c.key('m')
        self.assertEqual(self.send()[:8],pack('<HHI',2,0x411,0x384d5441))

    def test_bypass(self):
        for kind in (0,1,3,4,65535):
            self.reply()
            self.open()
            self.cam.key('r')
            self.cam.key('m')
            self.assertTrue(self.e.u32(HELD))
            self.assertEqual(self.send(kind),pack('<H',kind)+bytes(range(76)))
            self.assertEqual((self.e.u32(LAST),self.e.u32(HELD)),(0,0))
            self.reply(kind=kind)
            self.assertEqual(self.e.u32(LAST),0)

    def test_invalid(self):
        for rgb in [(0,16384,25600),(26000,16385,25500),(18000,16384,0)]:
            self.reply(*rgb)
            self.assertFalse(self.e.u32(LAST))
        self.open()
        self.assertEqual(h.sha(self.cam.draw().tobytes()),h.refined.cl.ui.geometry()['wb-1-1']['rgb_sha256'])
        self.cam.key('r')
        self.assertEqual(self.e.u32(t.D+0xb0),0x41574202)
        self.cam.key('m')
        self.reply()
        self.e.w16(t.WORK+0x24,1)
        self.open()
        self.cam.key('r')
        self.assertFalse(self.e.u32(HELD))

    def test_clear(self):
        for action in ('set','reset','reboot'):
            self.reply()
            self.open()
            self.cam.key('r')
            self.assertTrue(self.e.u32(HELD))
            self.cam.key('s' if action=='set' else 'm')
            if action!='set':
                self.cam.call(0x2105c,t.S)
                saved=bytearray(self.o.saved)
                if action=='reset':
                    saved[42]^=1
                self.e.eeprom=bytes(saved)
                self.cam.call(0x21848,t.S)
            self.assertEqual((self.e.u32(LAST),self.e.u32(HELD)),(0,0))

    def test_switch_film_while_held(self):
        c,e=self.cam,self.e
        for mode in (0,1,2):
            e.w32(X.MODE,0x57420000+mode if mode else 0)
            self.reply(41003,16384,19197)
            self.open()
            c.key('r')
            c.key('m')
            for _ in range(6):
                c.open()
                c.key('d')
                c.key('s')
                c.job()
                job=bytes(e.read(t.em.SCRATCH,78))
                self.assertEqual(job[:2],pack('<H',2))
                self.assertEqual(test_awb.TestAWB.send(self,job),
                                 pack('<4H',4,41003,16384,19197)+job[8:])
            self.open()
            c.key('r')
            c.key('m')
            expected=(pack('<HHI',2,0x410+mode,0x384d5441) if mode else
                      pack('<H',2)+bytes(range(6)))
            self.assertEqual(self.send()[:8],expected)

    def test_defensive_checks(self):
        e,c=self.e,self.cam
        for invalid in (0,1,0x3fff4000,0x40003fff,0x80000000):
            e.w32(HELD,invalid)
            self.assertEqual(self.send()[:8],pack('<HHI',2,0x411,0x384d5441))
        e.w32(HELD,0)
        self.reply()
        self.open()
        e.w32(t.D+0x20,4)
        c.key('r')
        self.assertEqual(e.u32(HELD),0)

    def test_hint_only(self):
        e,c=self.e,self.cam
        self.open()
        before=c.draw()
        self.reply()
        for name in ('hold-ready','hold-active'):
            if name=='hold-active':
                c.key('r')
            after=c.draw()
            self.assertNotEqual(after.tobytes(),before.tobytes())
            for box in [(0,0,320,170),(0,204,320,240)]:
                self.assertEqual(before.crop(box).tobytes(),after.crop(box).tobytes())
            after.save(h.FOLDER/(name+'.png'))

    def test_unpack(self):
        # Run actual ARM request copying, then the BF561 slot unpacker.
        c,e=self.cam,self.e
        jobs=[]
        for i in range(6):
            for off,val in zip(t.FIELDS,h.refined.cl.RECIPES[i]):
                e.w16(t.WORK+off,val)
            c.job()
            job=bytes(e.read(t.em.SCRATCH,78))
            self.reply()
            self.open()
            c.key('r')
            c.key('m')
            held=test_awb.TestAWB.send(self,job)
            self.assertEqual(held,pack('<4H',4,26800,16384,22000)+job[8:])
            jobs.extend([(stage,held) for stage in (-1,1)])
            self.open()
            c.key('r')
            c.key('m')
        source=(h.SRC/'trix_sim.s').read_text()
        # Begin at the mode branch, before the existing colour-table probe.
        # The unpacker writes the gain array via an absolute L1 address.
        source=source.replace('P0.L = 0x6982;', '''P3.L = 0x7664;
    P3.H = 0xff80;
    P0.L = 0x68c4;''')
        source=source[:source.index('    [--SP] = P5;')]+"""
    P0 = P3;
    R0 = [P0+8];
    R1 = [P0+16];
    R2 = [P0+20];
    R3 = [P0+24];
    DBG R0;
    DBG R1;
    DBG R2;
    DBG R3;
"""+source[source.index('    P5 += 0x30;'):]
        with TemporaryDirectory() as tmp:
            probe=Path(tmp)/'sample.s'
            probe.write_text(source)
            result=tri.dsp(self.o.image,jobs,probe=probe,fields=4)
        self.assertEqual(result,[(4,26800,16384,22000)]*len(jobs))

    def test_quick_raw(self):
        self.reply()
        self.open()
        self.cam.key('r')
        self.cam.key('m')
        self.o.double()
        self.cam.key('s')
        self.assertEqual(self.o.capture()[0],5)
        self.assertEqual(self.o.capture()[0],1)
        self.assertEqual(self.e.u32(HELD),26800+(22000<<16))

if __name__=='__main__':
    unittest.main(verbosity=2)
