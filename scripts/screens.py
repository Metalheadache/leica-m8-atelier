"""Render release UI states through the PXA emulator and check their native RGB pixels."""
import argparse
from unittest.mock import patch
import test_edition as X
import atelier_ui as ui
from test_edition import t

PREVIEWS = {
    'film':'armed-0-1', 'awb':'wb-0-1', 'quick-raw':'raw-on',
    'stats':'stats-3', 'exposure':'ev-07', 'iso':'iso-3'
}

def camera():
    image=ui.verify()
    with patch.object(X.ed,'build',return_value=(image,{})):
        X.Edition.setUpClass()
    o=X.Edition()
    with patch.object(t.em,'UC_HOOK_CODE',t.em.UC_HOOK_BLOCK):
        o.setUp()
    return o

def reset(o,look=0,mode=1):
    c,e=o.c,o.e
    c.setup(4,look,mode)
    if look==3:
        e.w16(t.WORK+8,3)
        e.w16(t.WORK+6,0)
    e.w32(X.MODE,0)
    e.w32(X.ONCE,0)
    e.w32(X.ONCE-4,0)
    e.w16(X.PREF,0)
    e.w32(t.D,t.gui.DLG_VT)

def enter(o,key):
    c,e=o.c,o.e
    family,a,*rest=key.split('-')
    reset(o)
    if family in ('film','armed'):
        if rest:
            active,focus=int(a),int(rest[0])
            reset(o,active)
            if family=='armed':
                o.double()
                c.call(X.TIMER,t.A,0)
                assert e.u32(X.ONCE)==X.RAW
            c.open()
            assert e.u32(t.D+0xb0)==t.TAG+active
            for _ in range(4):
                if e.u32(t.D+0xb0)==t.TAG+focus:break
                c.key('d')
            assert e.u32(t.D+0xb0)==t.TAG+focus
        else:
            reset(o,0,0 if a=='dng' else 6)
            c.open()
    elif family in ('wb','temp'):
        current=int(a)
        e.w16(X.PREF,0 if family=='wb' else 0x8123)
        e.w32(X.MODE,0x57420000+current if current else 0)
        c.open()
        c.key('i')
        for _ in range((int(rest[0])-current)%3):c.key('d')
    elif family=='stats':
        c.screen.body_ok=a!='6'
        t.gui.BODY[0xc8]=(1,int(a))
        c.open()
        c.key('i')
        c.key('i')
    elif family=='raw':
        o.double()
        if a=='off':
            c.call(X.TIMER,t.A,0)
            o.double()
    else:
        e.w32(t.D,ui.VTS[family])
        if family=='ev':t.dial.settings_block(e,ev=int(a))
        else:t.dial.settings_block(e,iso=65535 if a=='0' else int(a)-1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all',action='store_true',help='Verify all 98 states')
    args=parser.parse_args()
    emulator=camera()
    layout=ui.geometry()
    dest=ui.OUTPUT.parent/'screens'/ui.VERSION
    dest.mkdir(parents=True,exist_ok=True)
    keys=list(layout) if args.all else list(PREVIEWS.values())
    names={v:k for k,v in PREVIEWS.items()}
    for key in keys:
        enter(emulator,key)
        saved=emulator.c.settings()
        frame=emulator.c.draw()
        ui.require(saved==emulator.c.settings(),'Settings changed during redraw')
        ui.require(frame.size==(320,240) and frame.mode=='RGB' and
                   ui.sha(frame.tobytes())==layout[key]['rgb_sha256'],f'LCD mismatch for {key}')
        path=dest/(names.get(key,key)+'.png')
        frame.save(path)
        print(key,path.name,flush=True)
    print(f'{len(keys)} LCD states verified in {dest}')

if __name__=='__main__':
    main()
