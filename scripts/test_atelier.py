from pathlib import Path
import struct
import tempfile
import unittest
import numpy as np
import tifffile
import atelier as fw
import balance
import preview
import m8_wrapdng as wd

GOLDEN = '1a971ff639341bcb806900841935ef0425fe895a07ce187e68dd62be5cb70213'


class Firmware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = fw.DEFAULT.read_bytes()
        cls.image, cls.info = fw.build(cls.stock)
        cls.base = fw.m8patch.build(cls.stock, 'info', 'red')[1]

    def test_reproducible(self):
        self.assertEqual(fw.sha(self.image), GOLDEN)
        self.assertEqual(self.info['changed_jpeg_bytes'], 16037)

    def test_refuse_repatch_and_corruption(self):
        for bad in (self.image, self.base, self.stock[:-1], b'', b'X'+self.stock[1:]):
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                fw.build(bad)

    def test_writes_are_bounded(self):
        g = fw.gamma(self.stock)
        for pos in (0, g, g+0x1d0+18*14, g+0x410+7*2048, 186900, 1045956, -1):
            data = bytearray(self.image)
            data[pos] ^= 1
            with self.assertRaises(ValueError):
                fw.audit(self.stock, self.base, data)

    def test_stock_and_mono(self):
        grid = np.random.default_rng(4).random((180, 260, 3))
        self.assertTrue(np.array_equal(preview.render(self.image, grid, preview.LOOKS[0]),
                                      preview.render(self.stock, grid, preview.LOOKS[0])))
        mono = preview.render(self.image, grid, preview.LOOKS[3])
        self.assertEqual(np.ptp(mono, axis=2).max(), 0)

    def test_neutral_ramp(self):
        rgb = np.linspace(0, 1, 2048)[:, None, None] * np.ones(3)
        for look in preview.LOOKS[1:]:
            result = preview.render(self.image, rgb, look).astype(int)
            self.assertLessEqual(np.ptp(result, axis=2).max(), 1)
            self.assertTrue(np.all(np.diff(result, axis=0) >= 0))

    def test_stock_style_dng(self):
        # Synthetic single-IFD approximation to the stock CFA SubIFD.
        tags = [(271,'s',0,wd.MAKE,False), (272,'s',0,wd.MODEL,False),
                (33421,'H',2,(2,2),False), (33422,'B',4,(0,1,1,2),False),
                (50706,'B',4,(1,1,0,0),False), (50708,'s',0,wd.UNIQUE,False),
                (50712,'H',256,tuple(i*i//4 for i in range(256)),False),
                (50717,'I',1,16383,False), (50778,'H',1,21,False),
                (50721,'2i',9,tuple(n for x in wd.CM2 for n in (x,10000)),False),
                (50728,'2I',3,(1,2,1,1,2,3),False)]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'stock.DNG'
            tifffile.imwrite(path, np.full((2638,3920), 128, np.uint8), photometric=32803,
                             metadata=None, rowsperstrip=16, extratags=tags)
            rgb = preview.read_frame(path)
            np.testing.assert_allclose(rgb[10,10], [.50, .25, .375], atol=.002)


class WhiteBalance(unittest.TestCase):
    def test_weak_evidence_keeps_as_shot(self):
        wb = (30000, 16384, 21600)
        for value in ([0,0,0], [14000]*3, [2000,4000,3000], [5000,600,500]):
            self.assertEqual(balance.refine(wb, np.tile(value, (600,1))), wb)

    def test_neutral_support(self):
        wb = (32768, 16384, 24576)
        grid = np.arange(1,601)[:,None] * [6,12,8]
        self.assertEqual(balance.refine(wb, grid), wb)
        shifted = (27000, 16384, 28100)
        result = balance.refine(shifted, grid)
        self.assertTrue(result[0] > shifted[0] and result[2] < shifted[2])
        self.assertLessEqual(max(abs(np.array(result) / shifted - 1)), .0501)

    def test_foreign_data_rejected(self):
        with self.assertRaises(ValueError):
            balance.inspect(b'II*\0')
        with self.assertRaises(ValueError):
            balance.inspect(struct.pack('<4sI', b'II*\0', wd.BASE) + bytes(wd.RAW_SIZE-8))


if __name__ == '__main__':
    unittest.main()
