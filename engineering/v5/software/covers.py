"""Home diary cover. A draft lives in the requesting browser until explicitly saved."""
import io
import secrets
import threading

from flask import Response, abort, jsonify, request
from PIL import Image, ImageOps

import cutout
import portrait_api
from archive import MIB
from store import connect

MAX_PHOTOS = 6
MAX_BYTES = MAX_PHOTOS * 8 * MIB + MIB
_RENDER_LOCK = threading.BoundedSemaphore(1)


def scenery(now):
    """Use the household's clock, independently of speech and quiet hours."""
    season = ('winter','spring','summer','autumn')[now.month % 12 // 3]
    period = ('morning' if 5 <= now.hour < 10 else 'day' if 10 <= now.hour < 17
              else 'dusk' if 17 <= now.hour < 20 else 'night')
    return {'season': season, 'period': period}


def revision(db):
    row = db.execute('SELECT revision FROM cover WHERE slot=1').fetchone()
    return row[0] if row else 'default'


def read_photo(upload):
    if upload.stream.seek(0,2) > 8*MIB:
        abort(413,'사진 한 장의 용량은 8 MiB 이하여야 해요.')
    upload.stream.seek(0)
    try:
        with Image.open(upload.stream, formats=['JPEG','PNG','WEBP']) as source:
            if (source.width * source.height > 16_000_000 or min(source.size) < 48
                    or getattr(source, 'is_animated', False)):
                abort(400,'한 변이 48픽셀 이상인 1,600만 화소 이하의 정지 사진을 골라 주세요.')
            source.thumbnail((1200,1200), Image.Resampling.LANCZOS, reducing_gap=2)
            clean = ImageOps.exif_transpose(source).convert('RGB')
            clean.info.clear()
            if min(clean.size) < 48:
                abort(400,'너무 길거나 좁은 사진이에요. 강아지를 중심으로 잘라 주세요.')
            return clean
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError, TypeError, OverflowError):
        abort(400,'JPG, PNG, WebP 형식의 사진을 골라 주세요.')


def png(image):
    output = io.BytesIO()
    image.save(output, 'PNG', compress_level=4)
    return output.getvalue()


def checked_art(upload):
    # Reject oversized, opaque or empty drafts. Persist pixels only, no embedded data.
    try:
        with Image.open(upload.stream, formats=['PNG']) as source:
            if (source.size not in ((900,900),(1024,1024)) or source.mode != 'RGBA'
                    or getattr(source,'is_animated',False)):
                raise ValueError()
            alpha = source.getchannel('A').histogram()
            if min(sum(alpha[:32]),sum(alpha[224:])) < 10000:
                raise ValueError()
            return png(Image.frombytes('RGBA',source.size,source.tobytes()))
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError, TypeError):
        abort(400,'투명한 강아지 그림을 읽을 수 없어요. 다시 만들어 주세요.')


def render(path):
    files = request.files.getlist('photos')
    form = request.form
    if (set(request.files) != {'photos'} or not 1 <= len(files) <= MAX_PHOTOS
            or any(len(form.getlist(k)) != 1 for k in form)
            or form.get('pose') not in {str(i) for i in range(len(files))}):
        abort(400,'사진을 최대 6장까지 올리고 기준 사진을 한 장 골라 주세요.')
    remote = form.get('method') == 'openai'
    if remote:
        if set(form) != {'method','pose','consent'} or form.get('consent') != 'openai-portrait-paid':
            abort(400,'사진 전송과 유료 생성에 직접 동의해야 해요.')
    elif set(form) != {'method','pose'} or form.get('method') != 'local':
        abort(400,'그림을 만드는 방법을 확인해 주세요.')
    pose = int(form['pose'])
    images = [read_photo(f) for f in files]
    if remote:
        image = portrait_api.generate(path,images,pose)
        skipped = []
    else:
        try:
            import paint
            masks = [cutout.mask(image) for image in images]
            image, info = paint.render(images, masks, pose)
            skipped = info['skipped']
        except cutout.Unavailable as exc:
            abort(503,str(exc))
        except (ImportError,OSError):
            abort(503,'로컬 그림 도구를 시작하지 못했어요. 설치된 OpenCV와 NumPy를 확인해 주세요.')
        except ValueError as exc:
            abort(400,str(exc))
    response = Response(png(image),mimetype='image/png')
    response.headers['X-Skipped-Photos'] = ','.join(str(i+1) for i in skipped)
    return response


def attach(app,path):
    @app.get('/api/cover/options')
    def cover_options():
        with connect(path) as db:
            return jsonify(portrait_api.status(db))

    @app.get('/api/cover/image')
    def cover_image():
        with connect(path) as db:
            row = db.execute('SELECT art FROM cover WHERE slot=1 AND revision=?',
                             (request.args.get('v'),)).fetchone()
            if not row:
                abort(404)
            return Response(row[0],mimetype='image/png')

    @app.post('/api/cover/render')
    def cover_render():
        if not _RENDER_LOCK.acquire(blocking=False):
            abort(429,'다른 그림을 만드는 중이에요. 잠시 후 다시 시도해 주세요.')
        try:
            return render(path)
        finally:
            _RENDER_LOCK.release()

    @app.post('/api/cover')
    def cover_save():
        if (set(request.form) != {'revision'} or len(request.form.getlist('revision')) != 1
                or set(request.files) != {'art'} or len(request.files.getlist('art')) != 1):
            abort(400,'저장할 그림을 먼저 만들어 주세요.')
        art = checked_art(request.files['art'])
        token = secrets.token_hex(12)
        with connect(path,True) as db:
            if revision(db) != request.form['revision']:
                abort(409,'다른 기기에서 그림을 바꿨어요. 창을 다시 열어 확인해 주세요.')
            db.execute('INSERT OR REPLACE INTO cover(slot,revision,art) VALUES(1,?,?)',(token,art))
        return jsonify(revision=token)

    @app.delete('/api/cover')
    def cover_clear():
        params = request.get_json(silent=True)
        if not isinstance(params, dict) or set(params) != {'revision'} or not isinstance(params['revision'],str):
            abort(400)
        with connect(path,True) as db:
            if not db.execute('DELETE FROM cover WHERE slot=1 AND revision=?',(params['revision'],)).rowcount:
                abort(409,'현재 적용한 그림을 다시 확인해 주세요.')
        return jsonify(revision='default')
