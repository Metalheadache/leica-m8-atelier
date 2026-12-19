"""Regression and gain arithmetic checks using the verified Refined image."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
import refined as r
import verify_collection as vc
import check_awb_dsp as dsp
from atelier import gamma,lut
import preview

def check_gain(image):
    original=r.cl.OUTPUT.read_bytes()
    stock=dsp.a.dsp_block(dsp.a.film.verify())[1]
    old=dsp.a.dsp_block(original)[1]
    code=dsp.a.dsp_block(image)[1]
    cases=list(dsp.trials())
    cases.extend([(*c[:4],count,1,(2,0x411,0x384d5441))
                  for c in cases[::8] for count in (37,71,72,150)])
    with TemporaryDirectory() as folder:
        tmp=Path(folder)
        dsp.assemble(tmp,r.TOOLS)
        before,prior,after=[dsp.execute(tmp,r.TOOLS,block,cases) for block in (stock,old,code)]
    dsp.compare(cases[:2560],before[:2560],prior[:2560])
    changes=[0,0]
    for i,(case,base,last,result) in enumerate(zip(cases,before,prior,after)):
        cal,axis,point,group,count,weight,(kind,mode,marker)=case
        if (kind!=2 or marker!=0x384d5441 or mode not in (0x411,0x412)
             or (mode==0x411 and (count<36 or weight<=0))):
            r.require(result==base==last,f'Unexpected adjustment {i}')
            continue
        ratios=[]
        for j,raw in enumerate(base[3:]):
            q=[(cal[off+2*j]<<13)//(cal[off+1]+cal[off+3]) for off in (0,4)]
            slope=int(4*(q[1]-q[0])/(axis[2*j]-axis[2*j+1]))
            if mode==0x411:
                shift=2 if count>=72 else 3
                delta=((group[j]-point[j])*slope+(1<<(shift-1)))>>shift
            else:
                delta=((min,max)[j](q)*4-raw+4)>>3
            cap=raw//32-raw//128 if 4352<=raw<=15872 else 0
            ratios.append(raw+min(cap,max(-cap,delta)))
            r.require(abs(ratios[-1]-raw)<=abs(last[j+3]-raw),'Increased adjustment')
        green=max(16384,*ratios)
        expected=[(green<<14)//ratios[0],green,(green<<14)//ratios[1],*ratios]
        r.require(result==expected,f'Gain case {i}, {expected} vs {result}')
        changes[mode-0x411]+=result!=last
    r.require(min(changes)>0,'No change')
    print(len(cases),'Refined gain cases passed, changes from Collection',changes)

class Refined(vc.Collection):
    @classmethod
    def setUpClass(cls):
        image=r.verify()
        with patch.object(vc.X.ed,'build',return_value=(image,{})):
            vc.X.Edition.setUpClass.__func__(cls)

    def test_lcd(self):
        r.FOLDER.mkdir(exist_ok=True)
        with patch.object(vc,'DEST',r.FOLDER):
            super().test_lcd()

    def test_colour_and_gain_code_unchanged(self):
        base=r.cl.OUTPUT.read_bytes()
        g=gamma(base)
        restore=bytearray(self.image)
        start=r.aw.dsp_block(base)[0]+0x20be
        for off,n in [(start,296),(g+0x1d0+18*18,72),(g+0x410+14*2048,2048)]:
            self.assertNotEqual(restore[off:off+n],base[off:off+n])
            restore[off:off+n]=base[off:off+n]
        self.assertEqual(bytes(restore),base)
        with patch.object(self,'image',base):
            super().test_colour_and_gain_code_unchanged()
        for idx in (18,20):
            pair=np.array([lut.matrix(self.image,g,j) for j in (idx,idx+1)])
            np.testing.assert_array_equal(pair.sum(2),np.ones((2,3)))
            np.testing.assert_array_equal(pair[0,:,0],pair[1,:,0])
            self.assertEqual(np.all(pair==pair[:,:1]),idx==20)
        old,new=[np.array(lut.curve(d,g,14),int) for d in (base,self.image)]
        self.assertTrue(np.all(np.diff(new)>=0) and np.all(new>=old))
        self.assertTrue(np.array_equal(old[300:],new[300:]))
        ramp=np.repeat(np.array([0,.0225,.18,.5,1])[:,None],3,axis=1)
        a,b=[preview.render(d,ramp,r.cl.LOOKS[5]).astype(int) for d in (base,self.image)]
        self.assertTrue(4<=(b-a)[1,1]<=7)
        np.testing.assert_array_equal(a[[0,2,3,4]],b[[0,2,3,4]])

    def test_gain(self):
        check_gain(self.image)

if __name__=='__main__':
    unittest.main(verbosity=2)
