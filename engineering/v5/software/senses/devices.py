"""Optional Linux input adapters. Imports are lazy. No image crosses the worker boundary."""
from contextlib import contextmanager
from pathlib import Path
import re
import threading
import time

PIN = 29


def device_name(value):
    name = str(Path(value).resolve())
    if not re.fullmatch(r'/dev/video[0-9]+', name):
        raise ValueError('카메라는 로컬 /dev/videoN 장치만 사용하세요.')
    return name


def detector(cv):
    name = 'haarcascade_frontalface_default.xml'
    root = getattr(getattr(cv, 'data', None), 'haarcascades', '')
    paths = ([Path(root)] if root else []) + [Path('/usr/share/opencv4/haarcascades'),
                                               Path('/usr/share/opencv/haarcascades')]
    for directory in paths:
        if (directory / name).is_file():
            model = cv.CascadeClassifier(str(directory / name))
            if not model.empty():
                return model
    raise RuntimeError('OpenCV 정면 얼굴 분류기 파일을 확인하세요.')


def locate(cv, model, image):
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    height, width = gray.shape
    boxes = model.detectMultiScale(cv.equalizeHist(gray), scaleFactor=1.12,
                                   minNeighbors=6, minSize=(42,42))
    if len(boxes) != 1:
        return None
    x,y,w,h = map(int,boxes[0])
    if x <= 0 or y <= 0 or x+w >= width or y+h >= height:
        return None
    return (x + w/2)/width, (y + h/2)/height


def watch_camera(hub, done, path):
    import cv2 as cv
    cv.setNumThreads(1)
    model = detector(cv)
    cam = cv.VideoCapture(device_name(path), cv.CAP_V4L2)
    try:
        if not cam.isOpened():
            raise OSError()
        cam.set(cv.CAP_PROP_FRAME_WIDTH, 640)
        cam.set(cv.CAP_PROP_FRAME_HEIGHT, 480)
        cam.set(cv.CAP_PROP_BUFFERSIZE, 1)
        due = 0.
        while not done.is_set():
            stamp = time.monotonic()
            ok, image = cam.read()
            if not ok or image is None or image.shape[:2] != (480, 640):
                raise OSError()
            if stamp >= due:
                point = locate(cv, model, image)
                hub.sample('look', point, stamp)
                due = stamp+.09
            del image
            if "look" in hub.fault:
                break
    finally:
        cam.release()


def watch_touch(hub, done, pin):
    if pin != PIN:
        raise ValueError('검토한 물리 핀은 BOARD 29입니다.')
    import Jetson.GPIO as gpio
    gpio.setmode(gpio.BOARD)
    gpio.setup(pin, gpio.IN)
    try:
        if done.wait(1.):  # No touch during the TTP223 startup baseline.
            return
        while not done.is_set():
            stamp = time.monotonic()
            value = gpio.input(pin)
            if value not in (gpio.HIGH, gpio.LOW):
                raise OSError()
            hub.sample('pet', value == gpio.HIGH, stamp)
            if "pet" in hub.fault:
                break
            done.wait(.01)
    finally:
        gpio.cleanup(pin)


@contextmanager
def workers(hub, camera=None, touch_pin=None):
    done = threading.Event()
    jobs = []

    def run(name, fn, arg):
        try:
            fn(hub, done, arg)
        except Exception:
            if not done.is_set():
                hub.failed(name)
                print(f'{name} 센서 중지 · 장치와 권한, 의존성을 확인하세요.', flush=True)

    try:
        for name, fn, arg in (('look',watch_camera,camera), ('pet',watch_touch,touch_pin)):
            if arg is not None:
                thread = threading.Thread(target=run, args=(name,fn,arg), name='input-'+name,
                                          daemon=True)
                thread.start()
                jobs.append(thread)
        yield
    finally:
        # Stop output before awaiting a camera backend that might not return.
        done.set()
        with hub.c.lock:
            hub.c.closing = True
            hub.c.stop()
        for thread in jobs:
            thread.join(.6)
