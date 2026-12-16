"""A synthetic post-white-balance test signal for thin lamps, colour and shadow detail."""
import numpy as np


def light_test():
    y,x = np.indices((560,980),dtype=np.float32)
    background = .005 + .014*np.exp(-((x-490)**2+(y-250)**2)/125000)
    cam = background[...,None]*[.84,1.,1.15]
    def tube(x1,y1,x2,y2,r,colour):
        # Distance to the centre line of a horizontal/vertical segment or point.
        d = np.hypot(x-x.clip(x1,x2),y-y.clip(y1,y2))
        energy = (r+.5-d).clip(0,1)
        cam[:] += energy[...,None]*colour
    white = [1.,.98,.88]
    red = [1.,.20,.10]
    cyan = [.29,.78,1.]
    # Four lamp sizes against a dark field.
    for j,colour in enumerate((red,white,cyan)):
        xx = 90+j*110
        for i,r in enumerate((2,4,8,15)):
            tube(xx,95+i*78,xx,95+i*78,r,colour)
    # Neon strokes, joined but with small dark spaces.
    for i in range(3):
        a=425+135*i
        for yy in ([112,211,310] if i==0 else [112,310]):
            tube(a+9,yy,a+90,yy,4,white)
        for xx in (a,a+99):
            for yy in (122,221):
                tube(xx,yy,xx,yy+78,4,white)
    tube(818,112,906,112,4,red)
    tube(862,122,862,310,4,red)
    tube(424,365,903,365,1.75,cyan)
    # Greys, including white and a 1% shadow.
    for i,value in enumerate((0,.005,.01,.02,.04,.09,.18,.36,.54,.72,.90,1.)):
        cam[431:495,75+70*i:134+70*i,:]=value
    return cam.clip(0,1)
