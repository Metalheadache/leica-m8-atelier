from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from PIL import Image

import atelier as fw
import film
import preview
from fit_film import reference, summarize
from light_test import light_test
from tungsten import export, halation, LOOK, ICC


class Tungsten(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = fw.DEFAULT.read_bytes()
        cls.previous = fw.build(cls.stock, spectral=True)[0]
        cls.image, cls.info = fw.build(cls.stock, tungsten=True)

    def test_candidate(self):
        self.assertEqual(self.info['candidate_sha256'],
                         'b1e5c99490d2c8a39925754c0deb84eb8af34421ddbcee8b079f35559931bd30')
        self.assertEqual(self.info['changed_from_spectral'],9653)
        self.assertEqual(self.info['spectral_sha256'],fw.sha(self.previous))
        diff = np.frombuffer(self.image,'u1') != np.frombuffer(self.previous,'u1')
        g = fw.gamma(self.stock)
        diff[g+0x1d0:g+0x1d0+180] = False
        diff[g+0x410:g+0x410+10240] = False
        self.assertFalse(diff.any())

    def test_ramp(self):
        x = np.repeat(np.linspace(0,1,2048)[:,None],3,axis=1)
        y = preview.render(self.image,x,LOOK).astype(int)
        self.assertTrue((np.diff(y,axis=0)>=0).all())
        self.assertTrue((y[0]==0).all() and (y[-1]==255).all())
        self.assertLessEqual(np.ptp(y,axis=1).max(),1)

    def test_colour_target(self):
        path = film.DIR/'tungsten.cube'
        fit = film.load_fits(film.TUNGSTEN_FIT)[0]['tungsten']
        self.assertEqual(fit['cube_sha256'],fw.sha(path.read_bytes()))
        self.assertLess(fit['interpolation_de00'][1],.2)
        x = np.random.default_rng(435).uniform(.05,.85,(1024,3))
        target,_ = reference(self.stock,x,film.read_cube(path),fit)
        old,new = [summarize(preview.render(d,x,LOOK)/255,target)[0] for d in (self.previous,self.image)]
        self.assertLess(new,old)

    def test_disabled_and_uniform_fields(self):
        rgb = preview.render(self.image,light_test(),LOOK)
        np.testing.assert_array_equal(halation(rgb,0),rgb)
        for val in [0,100,180,231,255]:
            flat = np.full((140,200,3),val,dtype='uint8')
            np.testing.assert_array_equal(halation(flat),flat)
        with self.assertRaises(ValueError):
            halation(rgb,-1)

    def test_glow_outside_highlight(self):
        src = np.full((300,980,3),8,dtype=np.uint8)
        src[140:160,490:494] = 255
        save = src.copy()
        subtle,strong = [halation(src,level) for level in [1,2]]
        np.testing.assert_array_equal(save,src)
        np.testing.assert_array_equal(subtle[140:160,490:494],src[140:160,490:494])
        np.testing.assert_array_equal(subtle[:80],src[:80])
        r,g,b = subtle[150,489]
        self.assertTrue(r>g>b>=8)
        self.assertGreater(strong[150,489,0],r)
        self.assertTrue((strong>=subtle).all() and (subtle>=src).all())
        np.testing.assert_array_equal(halation(np.rot90(src)),np.rot90(subtle))

    def test_export_keeps_original_and_does_not_grade_jpeg_twice(self):
        with TemporaryDirectory() as root:
            src = Path(root)/'camera.jpg'
            out = Path(root)/'test.png'
            rgb = np.full((100,200,3),42,dtype=np.uint8)
            rgb[:,96:101] = 255
            Image.fromarray(rgb).save(src,icc_profile=ICC.tobytes(),quality=98)
            original = src.read_bytes()
            self.assertEqual(export(src,out,'off'), (200,100))
            with Image.open(src) as a, Image.open(out) as b:
                np.testing.assert_array_equal(np.asarray(a),np.asarray(b))
                self.assertIn('icc_profile',b.info)
            with self.assertRaises(FileExistsError):
                export(src,out,'subtle')
            with self.assertRaises(FileExistsError):
                export(src,src,'strong')
            self.assertEqual(src.read_bytes(),original)
