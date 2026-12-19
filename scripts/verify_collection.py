"""Run Performance regressions plus Collection ARM, BF561 and LCD checks."""
import unittest
from unittest.mock import patch
import numpy as np
import collection as cl
import preview
from collection import ui, gamma, lut
import verify_ui
from screens import X, t, enter, reset
from test_edition import tri

DEST=cl.FOLDER
NAMES=('classic','portrait','velvia','tungsten','trix','doublex')


def setlook(o,active,mode=1):
    reset(o,0,mode)
    for off,val in zip(t.FIELDS,cl.RECIPES[active] if active<6 else (1,3,1)):
        o.e.w16(t.WORK+off,val)


class Collection(verify_ui.Redesign):
    @classmethod
    def setUpClass(cls):
        with patch.object(X.ed,'build',return_value=(cl.verify(),{})):
            X.Edition.setUpClass.__func__(cls)

    def test_persistence(self):
        c,e=self.c,self.e
        for i in range(6):
            for mode in range(3):
                c.setup(2,1 if i==0 else 0,1)
                e.w32(X.MODE,0)
                before=c.settings()[0x6c:0x15c]
                c.open()
                for _ in range((i-(i==0))%6):
                    c.key('d')
                c.key('s')
                c.open()
                c.key('i')
                for _ in range(mode):
                    c.key('d')
                c.key('s')
                self.assertEqual(c.settings()[0x6c:0x15c],before)
                self.double()
                self.assertEqual(e.u32(X.ONCE),X.RAW)
                c.key('s')
                self.reboot()
                self.assertEqual((e.u16(t.S),e.u32(X.ONCE)),(4,0))
                c.open()
                self.assertEqual(e.u32(t.D+0xb0),t.TAG+i)
                c.key('i')
                self.assertEqual(e.u32(t.D+0xb0),0x41574200+mode)
                c.key('m')
                self.assertEqual(self.capture(),(1,98,0,2,2))

    def test_keys(self):
        c,e=self.c,self.e
        setlook(self,6)
        self.double()
        c.call(X.TIMER,t.A,0)
        before=c.settings()
        c.open()
        for key,i in zip('ucwrld',[5,4,5,0,5,0]):
            c.key(key)
            self.assertEqual(e.u32(t.D+0xb0),t.TAG+i)
        c.key('i')
        self.assertEqual(e.u32(t.D),ui.VTS['wb'])
        c.key('u')
        self.assertEqual(e.u32(t.D+0xb0),0x41574202)
        c.key('i')
        self.assertEqual(e.u32(t.D),ui.VTS['stats'])
        c.key('m')
        self.assertEqual(c.settings(),before)
        self.assertEqual(e.u32(X.ONCE),X.RAW)
        self.assertEqual(self.capture()[0],5)
        self.assertEqual(self.capture()[0],1)

    def test_guards(self):
        c,e=self.c,self.e
        for idx,mode,override,pos in [(3,0,65535,7),(7,1,65535,8),(4,6,65535,8),(4,1,5,8)]:
            c.setup(idx,0,mode,override)
            before=c.settings()
            c.open()
            self.assertEqual(e.u32(t.D+0xb0),t.TAG+pos)
            for key in 'udcws':
                c.key(key)
            self.assertEqual(c.settings(),before)
        for addr,value in [(t.S+2,5),(t.WORK+0x2c,0),(t.D+0x20,4),
                           (t.A+0x2548c,1),(t.A+0x2548c,256),(t.D+0xb0,1)]:
            setlook(self,0)
            c.open()
            c.key('u')
            e.w32(addr,value)
            before=c.settings()
            c.key('s')
            self.assertEqual(c.settings(),before)

    def test_all_tables(self):
        c=self.c
        jobs=[]
        for mode in range(1,6):
            for i,(_,space,sat,contrast,_) in enumerate(cl.LOOKS):
                c.setup(1,1 if i==0 else 0,mode)
                before=c.settings()[0x1c:0x15c]
                c.open()
                for _ in range((i-(i==0))%6):
                    c.key('d')
                c.key('s')
                self.assertEqual(before,c.settings()[0x1c:0x15c])
                self.assertEqual(c.job(),(space,contrast,sat))
                c.open()
                self.assertEqual(self.e.u32(t.D+0xb0),t.TAG+i)
                c.key('m')
                jobs.append(bytes(self.e.read(t.em.SCRATCH,78)))
        if not (tri.tools/'run').exists():
            self.skipTest('BF561 simulator missing')
        expected=[(7,7),(12,12),(9,9),(2,2),(8,5),(14,10)]
        # Run in separate batches to stay inside the DSP harness buffers.
        for stage in (-1,0):
            ptrs=tri.dsp(self.image,[(stage,job) for job in jobs])
            self.assertEqual(ptrs,[(0x410+2048*c,0x1d0+36*m) for c,m in expected]*5)

    def test_colour_and_gain_code_unchanged(self):
        old=ui.OUTPUT.read_bytes()
        g=gamma(old)
        self.assertEqual(X.ed.a.dsp_block(self.image),X.ed.a.dsp_block(old))
        for name,(a,n) in lut.wad(old).items():
            if name not in ('PXA','LUTS'):
                self.assertEqual(self.image[a:a+n],old[a:a+n])
        for i in range(15):
            t0=np.array(lut.curve(old,g,i))
            t1=np.array(lut.curve(self.image,g,i))
            self.assertEqual(np.array_equal(t0,t1),i not in (8,9,14))
            if i in (8,9,14):
                self.assertTrue(t1[0]==0 and t1[-1]==255 and np.all(np.diff(t1)>=0))
                self.assertEqual(np.argmax(t1==255),2047)
            if i==8:
                np.testing.assert_array_equal(t0[:615],t1[:615])
                self.assertTrue(np.all(t1<=t0))
            m=np.array([lut.matrix(self.image,g,j) for j in (2*i,2*i+1)])
            prior=np.array([lut.matrix(old,g,j) for j in (2*i,2*i+1)])
            self.assertEqual(np.array_equal(m,prior),i not in (9,10))
            self.assertEqual(np.all(m==m[:,:1]),i in (5,10))
            if i in (9,10):
                np.testing.assert_array_equal(m.sum(2),np.ones((2,3)))
                np.testing.assert_array_equal(m[0,:,0],m[1,:,0])

    def test_travel(self):
        # Check the actual quantized tables after conversion to display sRGB.
        # The input patches are white-balanced, camera-linear RGB.
        patches=np.array([[.05]*3,[.18]*3,[.5]*3,[.12,.24,.32],
                          [.10,.15,.08],[.38,.29,.21],[.4,.13,.09]])
        def sample(i):
            return preview.render(self.image,patches,cl.LOOKS[i]).astype(int)
        portrait,slide=map(sample,(1,2))
        for pixels in (slide,portrait):
            self.assertLessEqual(np.ptp(pixels[:3],axis=1).max(),1)
            self.assertEqual(np.argmax(pixels[3]),2)
            self.assertEqual(np.argmax(pixels[4]),1)
            self.assertEqual(np.argmax(pixels[6]),0)
        self.assertLessEqual(abs(slide[1,0]-portrait[1,0]),1)
        self.assertGreater(slide[2,0]-slide[0,0],portrait[2,0]-portrait[0,0]+20)
        self.assertGreater(np.ptp(slide[3]),np.ptp(portrait[3])+20)

    def test_retired_settings(self):
        # A stored Adobe RGB / Low / Low tuple must open as Custom and survive cancel.
        setlook(self,0)
        for off,value in zip(t.FIELDS,(1,0,0)):
            self.e.w16(t.WORK+off,value)
        before=self.c.settings()
        self.c.open()
        self.assertEqual(self.e.u32(t.D+0xb0),t.TAG+6)
        self.c.key('s')
        self.assertEqual(self.c.settings(),before)
        self.c.open()
        self.c.key('w')
        self.assertEqual(self.e.u32(t.D+0xb0),t.TAG)
        self.c.key('m')
        self.assertEqual(self.c.settings(),before)

    def test_lcd(self):
        # Use block hooks for the native text rasterizer like screens.py.
        with patch.object(t.em,'UC_HOOK_CODE',t.em.UC_HOOK_BLOCK):
            self.setUp()
        c,e=self.c,self.e
        DEST.mkdir(exist_ok=True)
        layout=ui.geometry()
        count=0
        with patch.dict(t.gui.BODY):
            for key in ['film-dng','film-blocked']+sum(ui.PAGES[1:],[]):
                enter(self,key)
                frame=c.draw()
                self.assertEqual(ui.sha(frame.tobytes()),layout[key]['rgb_sha256'],key)
                count+=1
        for armed in (False,True):
            for active in range(7):
                setlook(self,active)
                if armed:
                    self.double()
                    c.call(X.TIMER,t.A,0)
                before=c.settings()
                c.open()
                for step in range(6+(active==6)):
                    focus=(active+step)%6 if active!=6 else (6 if not step else step-1)
                    self.assertEqual(e.u32(t.D+0xb0),t.TAG+focus)
                    frame=c.draw()
                    count+=1
                    rgb=np.array(frame)
                    for i in range(6):
                        y=30+30*i
                        self.assertEqual(tuple(rgb[y,8]),(224,4,16) if i==focus else (0,0,0))
                        expected=(0,0,0)
                        if i==focus and active!=i:
                            expected=(216,220,216)
                        elif i==active and focus!=i:
                            expected=(248,252,248)
                        self.assertEqual(tuple(rgb[y+13,14]),expected)
                    if active==focus and not armed:
                        frame.save(DEST/((NAMES[active] if active<6 else 'custom')+'.png'))
                    if armed and active==1 and focus==2:
                        frame.save(DEST/'film.png')
                    self.assertEqual(c.settings(),before)
                    c.key('w')
                c.key('m')
        self.assertEqual(count,142)
        print('Verified',count,'LCD states')


if __name__=='__main__':
    unittest.main(verbosity=2)
