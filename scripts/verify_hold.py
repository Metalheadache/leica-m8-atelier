"""Run inherited Performance and Collection checks on the saved AWB Hold firmware."""
import unittest
from unittest.mock import patch
import awb_hold as h
import verify_refined as vr
from screens import X

class Integrated(vr.Refined):
    @classmethod
    def setUpClass(cls):
        image=h.verify()
        with patch.object(X.ed,'build',return_value=(image,{})):
            X.Edition.setUpClass.__func__(cls)

    def setUp(self):
        super().setUp()
        self.e.real+=h.REGIONS

    def test_lcd(self):
        with patch.object(vr.r,'FOLDER',h.FOLDER):
            super().test_lcd()

    def test_colour_and_gain_code_unchanged(self):
        base=h.refined.OUT.read_bytes()
        h.audit(base,self.image)
        pos,n=h.lut.wad(base)['PXA']
        # Undo only the audited ARM changes before the Refined colour check.
        restored=self.image[:pos]+base[pos:pos+n]+self.image[pos+n:]
        self.assertEqual(restored,base)
        with patch.object(self,'image',restored):
            super().test_colour_and_gain_code_unchanged()

if __name__=='__main__':
    unittest.main(verbosity=2)
