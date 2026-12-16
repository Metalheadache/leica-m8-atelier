"""Execute the actual INFO key, dialog, graphics, settings copy and job builder on an emulated PXA270."""
from struct import pack, pack_into
import unittest
import film_page as fp
import m8_inforender as gui
import m8_evtest as dial
import m8_emutest as em
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_PC
from PIL import Image

S=dial.SETTINGS
D=dial.DIALOG
A=dial.APP
P=S+0x1c
WORK=P+4*80
FIELDS=(0x1a,8,6)
LOOKS=((0,2,2),(2,2,2),(1,2,2),(0,0,3))
TAG=0x41544c00

class Camera:
    def __init__(self,pxa,fonts):
        self.screen=s=gui.Screen(pxa,fonts,None)
        self.e=e=s.e
        e.real=e.real+[(fp.LO,fp.HI),fp.d.REGIONS['eviso'],(0x219d4,0x219dc),
                       (0x21c24,0x21c74),(0x211e4,0x21600)]+fp.info.REAL
        for addr,name in fp.info.STUB_ADDRS.items():
            e.stubs[addr]=s._stub(name)
        e.stubs[0x35208]=s._stub('notify')
        for off,val in {0x10:240,0x14:320,0x18:0,0x1c:0}.items():
            e.w32(D+off,val)
        e.w32(D,gui.DLG_VT)
        e.w32(0xd4230,S)
        self.blank=em.make_eeprom(pxa,0,1)
        self.writes=[]
        self.painting=False
        def observe(uc,access,addr,size,value,_):
            if not em.STACK<=addr<em.STACK+0x10000 and not gui.FB<=addr<gui.FB+320*240*3:
                if self.painting:
                    # Stock dialog geometry cache, and C library bookkeeping for
                    # sprintf on the statistics page. No custom writes allowed.
                    pc=uc.reg_read(UC_ARM_REG_PC)
                    if 0x605ac<=pc<0x606b4 and (addr-D,size) in [(0x50,4),(0x54,4),(0x58,4),(0x5c,1)]:
                        return
                    if 0xb8000<=pc<0xb8400 and addr in (0x28,0xf12c8) and size==4:
                        return
                self.writes.append((addr,size))
        e.uc.hook_add(UC_HOOK_MEM_WRITE,observe)

    def setup(self,idx=4,look=0,comp=5,override=65535):
        e=self.e
        e.uc.mem_write(S,bytes(self.blank))
        e.w16(S,idx)
        e.w16(S+2,override)
        for i in range(6):
            p=P+i*80
            e.w16(p+0x20,i%5)
            e.w16(p+0x22,7+i)
            e.w16(p+0x2c,1)
        if idx<=4:
            p=P+idx*80
            e.w16(p+0x2c,comp)
            for off,val in zip(FIELDS,LOOKS[look] if look<4 else (1,3,1)):
                e.w16(p+off,val)
        e.w32(D+0x20,0)
        e.uc.mem_write(A+0x2548c,b'\0\0')
        self.writes.clear()
        self.screen.calls.clear()

    def call(self,*args):
        result=self.e.call(*args)
        assert self.e.uc.reg_read(UC_ARM_REG_SP)==em.STACK+0xf000
        return result
    def open(self):
        self.call(fp.info.KEY_HANDLER,A,ord('i'))
    def key(self,key):
        self.call(self.e.u32(self.e.u32(D)+0x2c),D,ord(key) if isinstance(key,str) else key)
    def draw(self):
        self.writes.clear()
        self.painting=True
        try:
            self.call(self.e.u32(self.e.u32(D)+0x24),D)
        finally:
            self.painting=False
        assert not self.writes,self.writes[:5]
        return Image.frombytes('RGB',(320,240),self.e.read(gui.FB,320*240*3))
    def settings(self):
        return bytes(self.e.read(S,0x1fc))
    def job(self):
        self.call(0x211e4,S,em.SCRATCH)
        return tuple(self.e.u16(em.SCRATCH+off) for off in (0x14,0x1a,0x1c))

class TestPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image,cls.report=fp.build()
        cls.pxa=fp.d.pxa_of(cls.image)
        cls.fonts=gui.gui_lumps(cls.image)
        cls.sym=fp.symbols()
    def setUp(self):
        self.cam=Camera(self.pxa,self.fonts)
    def test_handler(self):
        baseline=fp.d.pxa_of(fp.fw.TUNGSTEN.read_bytes())
        unknown=set()
        for state in dial.STATES:
            for key in 'isdmuwcv':
                def run(pxa):
                    return dial.run_key(pxa,'bfmem',state,ord(key),unknown,fp.d.REGIONS['eviso'])
                before,after=run(baseline),run(self.pxa)
                if before!=after:
                    self.assertEqual((state,key),('normal','i'))
                    self.assertIn(('write','app+0x70A4',4,self.sym['vt_film']),after)
        self.assertFalse(unknown)
    def test_open_browse_cancel(self):
        c=self.cam
        c.setup(1,2)
        before=c.settings()
        c.open()
        self.assertEqual(c.e.u32(D),self.sym['vt_film'])
        self.assertIn(('show',D,1),c.screen.calls)
        self.assertEqual(c.e.u32(D+0xb0),TAG+2)
        c.writes.clear()
        for key,cursor in zip('dwrulc',[3,0,1,0,3,2]):
            c.key(key)
            self.assertEqual(c.e.u32(D+0xb0),TAG+cursor)
        c.key('m')
        self.assertEqual(c.e.u32(D),gui.DLG_VT)
        self.assertEqual(c.settings(),before)
        self.assertEqual(c.writes,[(D+0xb0,4)]*6+[(D,4)])
        self.assertEqual(c.screen.calls[-1],('dialog_key',D,ord('s')))
    def test_commit_and_job(self):
        c=self.cam
        for i in range(5):
            for mode in range(1,6):
                for start in range(5):
                    for end in range(4):
                        c.setup(i,start,mode)
                        expected=bytearray(c.settings())
                        c.open()
                        self.assertEqual(c.e.u32(D+0xb0),TAG+start)
                        for _ in range(end+1 if start==4 else (end-start)%4): c.key('d')
                        c.writes.clear()
                        c.key('s')
                        self.assertEqual(c.e.u32(D),gui.DLG_VT)
                        if start!=end:
                            expected[0:2]=pack('<H',4)
                            src=0x1c+i*80
                            expected[WORK-S:WORK-S+80]=expected[src:src+80]
                            for off,v in zip(FIELDS,LOOKS[end]):
                                pack_into('<H',expected,WORK-S+off,v)
                            self.assertEqual(c.screen.calls[-2],('notify',gui.CTX2,A))
                        else:
                            self.assertEqual(c.writes,[(D,4)])
                        self.assertTrue(all((addr,size) in [(D,4),(S,2)] or WORK<=addr<=WORK+80-size
                                            for addr,size in c.writes))
                        self.assertEqual(c.settings(),expected)
                        self.assertEqual(c.job(),((1,2,0,1)[end],LOOKS[end][1],LOOKS[end][2]))
                        c.open()
                        self.assertEqual(c.e.u32(D+0xb0),TAG+end)
                        c.key('m')
    def test_invalid_or_disabled(self):
        c=self.cam
        for idx,mode,override,pos in [(3,0,65535,5),(7,1,65535,6),(4,6,65535,6),(4,1,5,6),(4,1,3,6)]:
            c.setup(idx,0,mode,override)
            before=c.settings()
            c.open()
            self.assertEqual(c.e.u32(D+0xb0),TAG+pos)
            for k in 'udcws': c.key(k)
            self.assertEqual(c.settings(),before)
            self.assertEqual(c.e.u32(D),gui.DLG_VT)
    def test_guard_before_commit(self):
        c=self.cam
        for addr,value in [(S+2,5),(WORK+0x2c,0),(D+0x20,4),(A+0x2548c,1),(A+0x2548c,256),(D+0xb0,1)]:
            c.setup()
            c.open()
            c.key('w')
            c.e.w32(addr,value)
            before=c.settings()
            c.writes.clear()
            c.key('s')
            self.assertEqual(c.settings(),before)
            self.assertEqual(c.writes,[(D,4)])
    def test_other_keys(self):
        c=self.cam
        c.setup()
        c.open()
        c.writes.clear()
        for key in range(256):
            if chr(key) not in 'misudwclr': c.key(key)
        self.assertEqual(c.writes,[])
    def test_stats(self):
        c=self.cam
        for k in 'ims':
            c.setup()
            before=c.settings()
            c.open()
            c.key('d')
            c.key('i')
            self.assertEqual(c.e.u32(D),self.sym['vt_stats'])
            c.draw()
            c.key(k)
            self.assertEqual(c.settings(),before)
            self.assertEqual(c.e.u32(D),gui.DLG_VT)
    def test_render(self):
        c=self.cam
        images=[]
        for i in range(5):
            c.setup(1,i)
            c.open()
            images.append(c.draw().tobytes())
            c.key('m')
        self.assertEqual(len(set(images)),5)

if __name__=='__main__':
    unittest.main()
