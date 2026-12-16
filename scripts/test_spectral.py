from pathlib import Path
import tempfile
import unittest
import numpy as np
import atelier as fw
import preview
import film
from fit_film import reference, summarize
from sample_film import lattice


class Spectral(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = fw.DEFAULT.read_bytes()
        cls.first, _ = fw.build(cls.stock)
        cls.image, cls.report = fw.build(cls.stock, True)
        cls.fits, _ = film.load_fits()

    def test_revision(self):
        self.assertEqual(self.report['candidate_sha256'],
                         'f4e8c8d1ef29c382bfb3b3de0ad19691544961cc534d03969e71c438aecc97bf')

    def test_diff(self):
        changes = np.frombuffer(self.first,'u1')!=np.frombuffer(self.image,'u1')
        # Only the JPEG matrices and listed tone slots. Includes sRGB Low mono.
        g = fw.gamma(self.stock)
        for i in (*range(12),*range(20,30)):
            a = g+0x1d0+18*i
            changes[a:a+18] = False
        for i in (*range(5),8,*range(10,15)):
            a = g+0x410+2048*i
            changes[a:a+2048] = False
        self.assertFalse(changes.any())

    def test_ramp(self):
        rgb = np.linspace(0,1,2048)[:,None]*np.ones(3)
        for look in preview.LOOKS[1:]:
            y = preview.render(self.image,rgb,look).astype(int)
            self.assertLessEqual(np.ptp(y,axis=1).max(),1)
            self.assertTrue(np.all(np.diff(y,axis=0)>=0))
            self.assertTrue((y[-1]==255).all() and (y[0]==0).all())

    def test_trix(self):
        g = fw.gamma(self.stock)
        levels = np.array(fw.lut.curve(self.image,g,8))
        self.assertGreater(levels[1024]-levels[102],151)
        self.assertLess(levels[1024]-levels[102],178)
        self.assertGreater(film.mono_print('tri')[16],film.mono_print('double')[16])
        self.assertEqual(np.ptp(preview.render(self.image,lattice(11),preview.LOOKS[3]),axis=1).max(),0)

    def test_all_contrasts_stock_reference(self):
        # Medium High is the one shared curve.
        for c in [0,1,2,4]:
            look=('reference',1,2,c,'')
            self.assertTrue(np.array_equal(preview.render(self.image,lattice(9),look),
                                           preview.render(self.stock,lattice(9),look)))

    def test_cube_order_and_domain(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'identity.cube'
            film.write_cube(path,'portrait',lattice(4).reshape(4,4,4,3))
            x = np.random.default_rng(7).random((50,3))
            np.testing.assert_allclose(film.apply_cube(film.read_cube(path),x),x,atol=1e-7)
            for bad in ('LUT_1D_SIZE 4','LUT_3D_SIZE 2\n0 0 1','DOMAIN_MIN 1 1 1','LUT_3D_SIZE 300'):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    film.read_cube(path)

    def test_synthetic_colour(self):
        x = np.random.default_rng(2026).random((16384,3))**2
        for name,look in zip(film.SPACES,preview.LOOKS[1:3]):
            path = film.DIR/f'{name}.cube'
            fit = self.fits[name]
            self.assertEqual(fw.sha(path.read_bytes()),fit['cube_sha256'])
            self.assertLess(fit['interpolation_de00'][1],.2)
            target, direct = reference(self.stock,x,film.read_cube(path),fit)
            for ref in [target,direct]:
                a,b = [summarize(preview.render(d,x,look)/255,ref) for d in (self.first,self.image)]
                self.assertLess(b[0],a[0])
