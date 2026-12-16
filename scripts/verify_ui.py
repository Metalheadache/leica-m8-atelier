"""Run the Performance Edition tests against the in-memory Direction B image."""
import unittest
from unittest.mock import patch
import numpy as np
from screens import X,t,ui,enter

class Redesign(X.Edition):
    @classmethod
    def setUpClass(cls):
        image=ui.verify()
        with patch.object(X.ed,'build',return_value=(image,{})):
            super().setUpClass()

    def test_dynamic(self):
        c=self.c
        with patch.dict(t.gui.BODY):
            enter(self,'stats-1')
            im1=np.asarray(c.draw())
            t.gui.BODY.update({0xe4:(4,1234567),0xc4:(4,42),0xdd:(1,98)})
            im2=np.asarray(c.draw())
        for start in (34,106,142):
            self.assertTrue(np.any(im1[start:start+30,160:,:]!=im2[start:start+30,160:,:]))
        self.assertTrue(np.array_equal(im1[67:100],im2[67:100]))

    def test_keys(self):
        c,e=self.c,self.e
        enter(self,'armed-4-4')
        before=c.settings()
        c.key('u')
        self.assertEqual(e.u32(t.D+0xb0),t.TAG+3)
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

    def test_dial(self):
        c,e=self.c,self.e
        t.dial.settings_block(e,ev=9,iso=0)
        c.call(0x44e30,t.A,ord('w'))
        self.assertEqual(e.u32(t.D),ui.VTS['ev'])
        c.key('d')
        self.assertEqual(e.u32(t.D),ui.VTS['iso'])
        c.key('w')
        self.assertEqual(e.u16(t.WORK+0x20),1)
        c.key('u')
        self.assertEqual(e.u32(t.D),ui.VTS['ev'])
        c.call(X.TIMER,t.A,0)
        self.assertEqual(e.u32(t.D),t.gui.DLG_VT)

if __name__=='__main__':
    unittest.main(verbosity=2)
