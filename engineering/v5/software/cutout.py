"""Local U²-NetP saliency. Only a verified, bundled graph is executable."""
import hashlib
from pathlib import Path
import threading

from PIL import Image

MODEL = Path(__file__).resolve().with_name('cutout_assets') / 'u2netp.onnx'
MODEL_SIZE = 4574861
SHA256 = '309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8'
SIZE = 320
_LOCK = threading.Lock()
_net = None


class Unavailable(RuntimeError):
    """Local dependencies or a usable graph are missing."""


def _weights():
    try:
        with MODEL.open('rb') as stream:
            graph = stream.read(MODEL_SIZE + 1)
    except OSError as exc:
        raise Unavailable('배경 분리 모델을 열 수 없어요. 설치 파일을 확인해 주세요.') from exc
    if len(graph) != MODEL_SIZE or hashlib.sha256(graph).hexdigest() != SHA256:
        raise Unavailable('배경 분리 모델이 손상되었어요. 원래 설치 파일로 복원해 주세요.')
    return graph


def _infer(cv, np, blob):
    # OpenCV Net keeps mutable input/output buffers. Reuse one instance in
    # the web worker and copy the fused d0 output before another request.
    global _net
    with _LOCK:
        if _net is None:
            graph = _weights()
            # OpenCV thread count is process-wide. The camera process is separate.
            if cv.getNumThreads() > 2:
                cv.setNumThreads(2)
            net = cv.dnn.readNetFromONNX(np.frombuffer(graph, dtype=np.uint8))
            net.setPreferableBackend(cv.dnn.DNN_BACKEND_OPENCV)
            net.setPreferableTarget(cv.dnn.DNN_TARGET_CPU)
            _net = net
        _net.setInput(blob)
        # This pinned graph exposes d0 as '1959' and six auxiliary predictions.
        return _net.forward('1959').copy()


def mask(image):
    """Return an equally sized Pillow L mask. White means salient foreground."""
    if (not isinstance(image, Image.Image) or image.mode != 'RGB'
            or min(image.size) < 1 or max(image.size) > 8192
            or image.width * image.height > 16_000_000):
        raise ValueError('배경 분리에는 한 변이 8192픽셀 이하인 1600만 화소 이내 RGB 사진이 필요해요.')
    try:
        import cv2 as cv
        import numpy as np
    except (ImportError, OSError) as exc:
        raise Unavailable('배경 분리에 필요한 OpenCV와 NumPy 설치를 확인해 주세요.') from exc

    reduced = image.resize((SIZE, SIZE), Image.Resampling.LANCZOS, reducing_gap=2)
    rgb = np.asarray(reduced, dtype=np.float32)
    rgb /= max(float(rgb.max()), 1.)
    rgb -= (0.485, 0.456, 0.406)
    rgb /= (0.229, 0.224, 0.225)
    blob = np.ascontiguousarray(rgb.transpose(2, 0, 1)[None])
    try:
        result = _infer(cv, np, blob)
    except (cv.error, AttributeError, TypeError, SystemError) as exc:
        raise Unavailable('배경 분리 모델을 실행할 수 없어요. OpenCV DNN 지원을 확인해 주세요.') from exc
    if result.shape != (1, 1, SIZE, SIZE) or not np.isfinite(result).all():
        raise Unavailable('배경 분리 모델의 출력 형식을 확인해 주세요.')

    matte = result[0, 0]
    lo, hi = float(matte.min()), float(matte.max())
    # A weak, nearly constant result should not be stretched into strong noise.
    if hi - lo > 0.1:
        matte -= lo
        matte /= hi - lo
    pixels = np.rint(matte.clip(0, 1) * 255).astype('uint8')
    return Image.fromarray(pixels).resize(image.size, Image.Resampling.LANCZOS)
