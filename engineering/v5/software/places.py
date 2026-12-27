"""One household's painted backdrop. Drafts are returned to the requesting tab only."""
import io
import secrets
import threading

from flask import Response, abort, jsonify, request
from PIL import Image, ImageFilter, ImageOps

from archive import MIB
from covers import read_photo
from store import connect


SIZE = (1200, 720)
_RENDER = threading.BoundedSemaphore(1)


def state(db):
    row = db.execute('SELECT revision, art IS NOT NULL FROM place WHERE slot=1').fetchone()
    return dict(revision=row[0], custom=bool(row[1])) if row else dict(revision='default', custom=False)


def _jpeg(image):
    buf = io.BytesIO()
    image.save(buf, 'JPEG', quality=94)
    return buf.getvalue()


def landscape(image):
    """Paint broad washes first, then add the same paper grain as the portrait."""
    import numpy as np
    from paint import _blur, _brush

    crop = ImageOps.fit(image, SIZE, method=Image.Resampling.LANCZOS)
    light = crop.convert('L')
    detail, pigment = _brush(light, np.random.default_rng(5250))
    # Leave high contrast lines clear while grouping small foliage into wash patches.
    washes = crop.resize((600, 360), Image.Resampling.BOX).filter(
        ImageFilter.MedianFilter(3)).resize(SIZE, Image.Resampling.BICUBIC)
    luma = np.asarray(light, dtype=np.float32)
    result = []
    for k, (plane, wash) in enumerate(zip(crop.split(), washes.split())):
        under = _blur(wash, 1.8)
        strokes = under + (.20 + .69*detail)*(_blur(plane, .8)-under)
        strokes += .17*(strokes-luma) + pigment
        paper = .91*strokes + (27, 23, 19)[k]
        result.append(Image.fromarray(paper.clip(0, 255).astype(np.uint8)))
    return Image.merge('RGB', result)


def _art(file):
    """Treat a returned draft as untrusted. Keep only decoded RGB pixels."""
    if file.stream.seek(0, 2) > 3*MIB:
        abort(413)
    file.stream.seek(0)
    try:
        with Image.open(file.stream, formats=['JPEG']) as image:
            if image.mode != 'RGB' or image.size != SIZE:
                raise ValueError()
            return _jpeg(Image.frombytes('RGB', SIZE, image.tobytes()))
    except (Image.DecompressionBombError, OSError, SyntaxError, TypeError, ValueError, OverflowError):
        abort(400, '배경을 다시 만들어 주세요.')


def attach(app, path):
    with connect(path, True) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS place(
            slot INTEGER PRIMARY KEY CHECK(slot=1), revision TEXT NOT NULL, art BLOB)''')

    @app.get('/api/place/image')
    def place_image():
        with connect(path) as db:
            row = db.execute('SELECT art FROM place WHERE slot=1 AND revision=?',
                             (request.args.get('v'),)).fetchone()
            if not row or row[0] is None:
                abort(404)
            return Response(row[0], mimetype='image/jpeg')

    @app.post('/api/place/render')
    def place_render():
        if not _RENDER.acquire(blocking=False):
            abort(429, '다른 배경을 그리고 있어요. 잠시 뒤 다시 시도해 주세요.')
        try:
            if request.form or set(request.files) != {'photo'} or len(request.files.getlist('photo')) != 1:
                abort(400, '장소 사진 한 장만 골라 주세요.')
            photo = read_photo(request.files['photo'])
            try:
                output = landscape(photo)
            except ImportError:
                abort(503, '배경을 그리려면 기기에 NumPy를 설치해 주세요.')
            return Response(_jpeg(output), mimetype='image/jpeg')
        finally:
            _RENDER.release()

    def replace(revision, art):
        if not isinstance(revision, str):
            abort(400)
        with connect(path, True) as db:
            prev = state(db)
            if revision != prev['revision'] or (art is None and not prev['custom']):
                abort(409, '다른 기기에서 배경이 바뀌었어요. 창을 다시 열어 주세요.')
            # Rotate even on reset so an old draft cannot overwrite a newer reset.
            db.execute('INSERT OR REPLACE INTO place(slot,revision,art) VALUES(1,?,?)',
                       (secrets.token_hex(12), art))
            return jsonify(state(db))

    @app.post('/api/place')
    def place_save():
        if (set(request.form) != {'revision'} or len(request.form.getlist('revision')) != 1
                or set(request.files) != {'art'} or len(request.files.getlist('art')) != 1):
            abort(400, '적용할 배경 한 장을 선택해 주세요.')
        return replace(request.form['revision'], _art(request.files['art']))

    @app.delete('/api/place')
    def place_clear():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or set(body) != {'revision'}:
            abort(400)
        return replace(body['revision'], None)
