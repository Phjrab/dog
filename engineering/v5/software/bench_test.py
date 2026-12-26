"""Exercise a real controller process via a PTY and C++ firmware. All data is temporary."""
import json
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile
import time

from drive.ipc import call
from drive.planner import EXAMPLE, plan, calibration
from server import create_app, DEFAULT_ORIGIN
from store import init, connect, issue_pairing

HERE=Path(__file__).resolve().parent


def until(db, predicate, timeout=5):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        state=call(db)
        if state['phase']=='fault':
            raise RuntimeError(state)
        if predicate(state):
            return state
        time.sleep(.05)
    raise TimeoutError(state)


def run():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        db=init(root)
        exe=str(root/'host')
        subprocess.run(['c++','-std=c++17','-O2',str(HERE/'firmware/host.cpp'),'-o',exe],check=True)
        # Synthetic calibration is scoped to this newly allocated PTY, never a USB device.
        cal=json.loads(EXAMPLE.read_text())
        cal['interlock_tested']=True
        for axis in cal['axes'].values():
            axis['verified']=True
        profile=root/'fixture.json'
        profile.write_text(json.dumps(cal))
        a,b=pty.openpty()
        host=subprocess.Popen([exe,'--enable','--interlock-ok'],stdin=a,stdout=a)
        env=dict(os.environ,MALTESE_HOME=str(root))
        proc=None
        try:
            time.sleep(.35)
            proc=subprocess.Popen([sys.executable,'-B',str(HERE/'motor.py'),'serve',
                                   '--port',os.ttyname(b),'--calibration',str(profile)],env=env)
            s=until(db,lambda s:s['phase']=='idle')
            assert s['mode']=='usb' and not s['manual'] and not s['arrival']
            browser=create_app(root,DEFAULT_ORIGIN).test_client()
            opts={'base_url':DEFAULT_ORIGIN,'headers':{'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'}}
            with connect(db,True) as conn:
                code=issue_pairing(conn)
            assert browser.post('/api/login',json={'code':code},**opts).status_code==200
            key=browser.post('/api/phone-token',json={},**opts).json['token']
            def phone(action):
                res=browser.post('/api/phone/'+action,base_url=DEFAULT_ORIGIN,
                                 headers={'Authorization':'Bearer '+key})
                assert res.status_code==204
            phone('away')
            subprocess.run([sys.executable,'-B',str(HERE/'motor.py'),'allow','arrival','--seconds','20'],
                           env=env,stdout=subprocess.DEVNULL,check=True)
            phone('home')
            start=until(db,lambda s:s['phase']=='playing')
            assert start['action']=='greet' and not start['arrival']
            phone('home')
            end=until(db,lambda s:s['phase']=='idle',timeout=16.)
            assert end['result']=='done' and end['done']==len(plan(calibration(),'greet'))
            assert not end['manual'] and not end['arrival']
            assert end['pwm_us']==[1500]*4
            assert browser.get('/api/drive',**opts).json['done']==end['done']
            assert browser.post('/api/drive',json={'action':'wag','ticket':'0'*24},**opts).status_code==409
            print('phone -> SQLite -> Jetson -> PTY -> Pico host -> dashboard OK',end['done'],'frames')
        finally:
            for child in (proc,host):
                if child is not None:
                    child.terminate()
                    child.wait(3)
            os.close(a)
            os.close(b)


if __name__=='__main__':
    run()
