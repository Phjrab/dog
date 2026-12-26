"""Local sensor tests. No Linux camera, GPIO line or serial device is opened."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import sys

from drive.control import Controller, Refused
from drive.ipc import dispatch
from drive.link import Simulation
from drive.planner import ACTIONS, ZERO, calibration, library, reaction
from senses.devices import detector, device_name, locate, watch_camera, watch_touch
from senses.filters import Contact, Gaze, profile, target

AXES = calibration()
PLANS = library(AXES)


class Signal(unittest.TestCase):
    def test_bounds_and_deadband(self):
        p = profile()
        self.assertEqual(target(p, .53, .47), (0,0))
        self.assertEqual(target(p, 1, 0), (2,4))
        self.assertEqual(target(p, 0, 1), (-2,-4))
        p.update(pitch_sign=-1, yaw_sign=-1)
        self.assertEqual(target(p, 0, 1), (2,4))
        for value in (True, '0.5', None, -.01, 1.1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                target(p,value,.5)

    def test_measurements_are_strict(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'s.json'
            for k,v in [('yaw_gain',float('nan')),('pitch_sign',True),('touch_verified',1),
                        ('cx',.2),('camera_verified','yes'),('extra',0)]:
                path.write_text(json.dumps({**profile(), k:v}))
                with self.assertRaises(ValueError):
                    profile(path)

    def test_filter_detects_stable_single_face_once(self):
        g = Gaze()
        self.assertIsNone(g.update((.6,.4), .1))
        self.assertIsNone(g.update((.6,.4), .2))
        self.assertIsNotNone(g.update((.61,.42), .3))
        self.assertIsNone(g.update((.61,.43), .4))
        self.assertIsNone(g.update(None, .5))
        self.assertIsNone(g.point)
        self.assertIsNone(g.update((.6,.2), .6))
        self.assertIsNone(g.update((.6,.7), .7))
        self.assertIsNone(g.update((.6,.7), 1.7))

    def test_release_only_and_bounce(self):
        c = Contact()
        for value, at in [(True,0),(True,1),(False,1.1),(False,1.4),
                          (True,1.5),(False,1.53),(False,1.8),
                          (True,2),(True,2.1),(False,2.15),(False,2.3)]:
            self.assertIsNone(c.update(value, at))
        self.assertEqual(c.update(False,2.4),2)
        for value, at in [(False,2.5),(True,3),(True,3.3),(True,6),
                          (False,6.1),(False,6.5)]:
            self.assertIsNone(c.update(value,at))

    def test_preflight_four_axes(self):
        self.assertFalse(set(ACTIONS) & {'look','pet'})
        for args,expected in [(('look',2,-4),{0,2}), (('pet',),{1,3})]:
            frames = reaction(AXES,*args)
            self.assertEqual(frames[0].degrees, ZERO)
            self.assertEqual(frames[-1].degrees, ZERO)
            self.assertEqual({i for f in frames for i,x in enumerate(f.degrees) if x}, expected)
            self.assertLess(len(frames), 150)
        with self.assertRaises(ValueError):
            reaction(AXES,'look',2.1,0)
        with self.assertRaises(ValueError):
            reaction(((1499,1500,1501,6),*AXES[1:]),'look',1,2)

    def test_local_paths_and_ambiguity(self):
        for path in ('rtsp://example.invalid/test','/tmp/file.mp4','/dev/video1?x','/dev/video-1'):
            with self.assertRaises(ValueError):
                device_name(path)
        cv, model = Mock(), Mock()
        cv.cvtColor.return_value.shape=(480,640)
        box = (120,80,80,80)
        for boxes, expected in [([],None),([box,box],None),([(0,0,40,40)],None),
                                ([box],(.25,.25))]:
            model.detectMultiScale.return_value = boxes
            self.assertEqual(locate(cv,model,None),expected)

    def test_opencv_blank_frame(self):
        try:
            import cv2
            import numpy
        except ImportError:
            self.skipTest('Optional OpenCV runtime')
        self.assertIsNone(locate(cv2,detector(cv2),numpy.zeros((480,640,3),numpy.uint8)))

    def test_camera_closed_on_read_failure(self):
        cv = Mock()
        cap = cv.VideoCapture.return_value
        cap.read.return_value = (False,None)
        with patch.dict(sys.modules, {'cv2':cv}), patch('senses.devices.detector'):
            with self.assertRaises(OSError):
                watch_camera(Mock(),threading.Event(),'/dev/video0')
        cap.release.assert_called_once()

    def test_gpio_is_input_only_and_cleaned_up(self):
        jetson, gpio, done, hub = Mock(), Mock(), Mock(), Mock()
        jetson.GPIO = gpio
        gpio.input.return_value = gpio.LOW
        done.wait.side_effect = [False,True]
        done.is_set.side_effect = [False,True]
        hub.fault = set()
        with patch.dict(sys.modules, {'Jetson':jetson,'Jetson.GPIO':gpio}):
            watch_touch(hub, done, 29)
        gpio.setup.assert_called_once_with(29,gpio.IN)
        gpio.output.assert_not_called()
        gpio.cleanup.assert_called_once_with(29)
        self.assertEqual(hub.sample.call_args.args[:2],('pet',False))


class HardwareStub(Simulation):
    hardware = True


class Interaction(unittest.TestCase):
    def make(self, physical=True, verified=True, gpio=False):
        p = dict(profile(),camera_verified=verified,touch_verified=verified)
        c = Controller(HardwareStub() if physical else Simulation(),PLANS,axes=AXES,config=p,
                       camera=physical,gpio=gpio)
        self.addCleanup(c.close)
        return c

    def test_demo_ipc_and_size(self):
        c = self.make(False)
        state = dispatch(c,dict(command='face',x=.77,y=.21))
        self.assertEqual(state['outcome'],'started')
        self.assertEqual(state['face'],dict(x=.77,y=.21))
        self.assertEqual(dispatch(c,dict(command='touch'))['outcome'],'blocked')
        state = dispatch(c,dict(command='senses'))
        self.assertLess(len(json.dumps(state).encode('ascii'))+1,2048)
        self.assertNotIn('ticket',state)
        c.stop()
        for data in [dict(command='touch',physical=True),dict(command='face',x=True,y=.3),
                     dict(command='play',action='look',ticket='')]:
            with self.assertRaises(Refused):
                dispatch(c,data)

    def test_virtual_never_hardware(self):
        c = self.make(gpio=True)
        for _ in range(4):
            c.senses.sample('pet',False,c.clock())
            time.sleep(.075)
        c.allow('pet',3)
        self.assertEqual(dispatch(c,dict(command='touch'))['outcome'],'preview')
        self.assertEqual(c.permit,'pet')
        with self.assertRaises(Refused):
            dispatch(c,dict(command='face',x=.5,y=.1))
        self.assertIsNone(c.worker)

    def test_only_new_post_permit_samples_and_stop_on_loss(self):
        c = self.make()
        def see(v=(.75,.2)):
            c.senses.sample('look',v,c.clock())
        for _ in range(3):
            see()
        self.assertIsNone(c.worker)
        c.allow('look',4)
        see()
        see()
        self.assertIsNone(c.worker)
        see()
        self.assertEqual(c.action,'look')
        self.assertEqual(c.permit,'')
        see(None)
        c.worker.join(1)
        self.assertEqual(c.result,'stopped')
        self.assertIsNone(c.link.previous)
        self.assertIsNone(c.senses.status()['face'])

    def test_live_release_and_gpio_recontact(self):
        c = self.make(gpio=True)
        def sample(high, count):
            for _ in range(count):
                c.senses.sample('pet',high,c.clock())
                time.sleep(.05)
        sample(False,5)
        c.allow('pet',4)
        sample(True,3)
        self.assertIsNone(c.worker)
        sample(False,5)
        self.assertEqual(c.action,'pet')
        self.assertEqual(c.senses.status()['touch'],'gpio')
        sample(True,1)
        c.worker.join(1)
        self.assertEqual(c.result,'stopped')
        self.assertEqual(c.permit,'')

    def test_unverified_or_stale_sensor_is_blocked(self):
        for verified in [False,True]:
            c = self.make(verified=verified)
            now = [101.]
            c.clock = lambda:now[0]
            c.senses.sample('look',None,now[0])
            with self.assertRaises(Refused):
                c.allow('look',11 if verified else 5)
            if verified:
                c.allow('look',1)
                now[0] += .5
                self.assertFalse(c.senses.status()['ready']['look'])
                self.assertEqual(c.permit,'')
                c.senses.sample('look',(.8,.4),now[0])
                self.assertEqual(c.senses.status()['camera'],'error')
            self.assertIsNone(c.worker)

    def test_gaze_requires_clear_hand_if_touch_sensor_configured(self):
        c = self.make(gpio=True)
        c.senses.sample('look',None,c.clock())
        c.senses.sample('pet',True,c.clock())
        with self.assertRaises(Refused):
            c.allow('look',1)

    def test_stale_detection_while_playing_stops_output(self):
        c = self.make()
        c.senses.sample('look',None,c.clock())
        c.allow('look',2)
        for _ in range(3):
            c.senses.sample('look',(.8,.2),c.clock())
        c.worker.join(1)
        self.assertIsNone(c.link.previous)
        self.assertEqual(c.result,'stopped')


if __name__ == '__main__':
    unittest.main()
