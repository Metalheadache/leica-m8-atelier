"""Emulate the two INFO pages, Leica job builder and actual ARM review call."""
import unittest
from struct import pack,unpack
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R5,UC_ARM_REG_R6,UC_ARM_REG_R7,
                               UC_ARM_REG_R8,UC_ARM_REG_SP,UC_ARM_REG_PC)
import awb_build as a
import test_film_page as t

STATE=0x1531fc
MARK=0x57420000
CURSOR=t.D+0xb0

class TestAWB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        img,cls.report=a.build()
        cls.pxa=a.film.d.pxa_of(img)
        cls.fonts=t.gui.gui_lumps(img)
        cls.sym=a.arm()[1]

    def setUp(self):
        c=self.cam=t.Camera(self.pxa,self.fonts)
        c.e.real+=[a.EXTRA,(0x21000,0x21a00),(0x3b544,0x3b558),(0x908d8,0x908f4)]
        c.setup(1,0)
        c.e.w32(STATE,0)

    def wb(self):
        c=self.cam
        c.open()
        self.assertEqual(c.e.u32(t.D),self.sym['vt_film'])
        c.key('i')
        self.assertEqual(c.e.u32(t.D),self.sym['vt_wb'])

    def test_browse(self):
        c=self.cam
        before=c.settings()
        c.open()
        c.draw()
        c.key('d')
        c.key('i')
        c.draw()
        for key,pos in zip('dwrulc',[1,2,0,2,1,0]):
            c.key(key)
            self.assertEqual(c.e.u32(CURSOR),0x41574200+pos)
        c.key('d')
        c.key('i')
        self.assertEqual(c.e.u32(t.D),self.sym['vt_stats'])
        c.draw()
        c.key('i')
        self.assertEqual(c.e.u32(t.D),t.gui.DLG_VT)
        self.assertEqual(c.settings(),before)
        self.assertEqual(c.e.u32(STATE),0)

    def test_commit(self):
        c=self.cam
        before=c.settings()
        for i in (1,2,0):
            self.wb()
            c.key('d')
            c.writes.clear()
            c.key('s')
            self.assertEqual(c.writes,[(STATE,4),(t.D,4)])
            self.assertEqual(c.e.u32(STATE),MARK+i if i else 0)
            self.assertEqual(c.settings(),before)
            self.wb()
            self.assertEqual(c.e.u32(CURSOR),0x41574200+i)
            c.draw()
            c.key('d')
            c.key('m')
            self.assertEqual(c.e.u32(STATE),MARK+i if i else 0)
        self.wb()
        c.key('d')
        c.e.w32(t.D+0x20,4)
        c.key('s')
        self.assertEqual(c.e.u32(STATE),0)

    def send(self,data):
        e=self.cam.e
        uc=e.uc
        sp=t.em.STACK+0xf000
        uc.reg_write(UC_ARM_REG_SP,sp)
        uc.reg_write(UC_ARM_REG_R8,3)
        for reg,val in zip((UC_ARM_REG_R5,UC_ARM_REG_R6,UC_ARM_REG_R7),unpack('<3I',data[:12])):
            uc.reg_write(reg,val)
        uc.mem_write(sp,data[12:])
        e.err=None
        uc.emu_start(0x3b544,0x908f4,count=80)
        self.assertFalse(e.err)
        self.assertEqual(uc.reg_read(UC_ARM_REG_PC),0x908f4)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0),3)
        return bytes(e.read(sp-12,78))

    def test_request(self):
        c=self.cam
        for mode in (0,MARK+1,MARK+2,MARK+3,1,0xffffffff):
            c.e.w32(STATE,mode)
            for kind in (0,1,2,3,4,65535):
                data=pack('<H',kind)+bytes(range(76))
                expected=data
                if kind==2 and mode in (MARK+1,MARK+2):
                    expected=pack('<HHI',2,0x410+mode-MARK,0x384d5441)+data[8:]
                self.assertEqual(self.send(data),expected)

    def test_film_and_wb(self):
        c=self.cam
        for enabled,kelvin,preset,kind in [(0,65535,0,2),(1,3200,0,3),(1,5500,0,3),
                                            (1,65535,100,4),(1,65535,1,0)]:

            for recipe in range(4):
                c.setup(1,0)
                c.e.w32(STATE,0)
                c.e.w16(t.P+80+0x24,enabled)
                c.e.w16(t.P+80+0x38,kelvin)
                c.e.w32(t.P+80+0x28,preset)
                for j,value in enumerate([26800,16384,22000]):
                    c.e.w32(t.P+80+0x3c+j*4,value)
                self.wb()
                c.key('u')
                c.key('s')
                c.open()
                for _ in range(recipe):
                    c.key('d')
                c.key('s')
                c.job()
                data=bytes(c.e.read(t.em.SCRATCH,78))
                self.assertEqual(data[:2],pack('<H',kind))
                self.assertEqual(self.send(data),pack('<HHI',2,0x412,0x384d5441)+data[8:] if kind==2 else data)
                self.assertEqual(c.e.u32(STATE),MARK+2)

if __name__=='__main__':
    unittest.main()
