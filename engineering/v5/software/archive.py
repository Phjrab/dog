"""One local memory per media item. Do not keep source paths, EXIF or untrusted movies."""
from datetime import date, datetime
import hashlib
import io
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

from flask import abort, jsonify, request, send_file
from PIL import Image, ImageOps
from store import MAX_MEMORIES, connect

MIB=1024**2
VIDEO_LIMIT=64*MIB
CAP=1024*MIB
WORKER=threading.BoundedSemaphore(1)


def detect_date(img):
    try:
        exif=img.getexif()
        when=exif.get_ifd(34665).get(36867) or exif.get(36867) or exif.get(306)
        return datetime.strptime(str(when)[:10],'%Y:%m:%d').date().isoformat()
    except (ValueError,KeyError,TypeError,OSError,AttributeError):
        return None


def jpeg(image,edge):
    image.thumbnail((edge,edge),Image.Resampling.LANCZOS)
    buffer=io.BytesIO()
    image.save(buffer,'JPEG',quality=87,optimize=True)
    return buffer.getvalue()


def photo_bytes(upload,edge=1920,minimum=1):
    if upload.stream.seek(0,2)>8*MIB:
        abort(413)
    upload.stream.seek(0)
    try:
        with Image.open(upload.stream,formats=['JPEG','PNG','WEBP']) as img:
            if (img.width*img.height>16_000_000 or min(img.size)<minimum
                    or getattr(img,'is_animated',False)):
                abort(400,'사진 크기를 확인해 주세요. 최대 1,600만 화소의 정지 사진만 가능해요.')
            when=detect_date(img)
            clean=ImageOps.exif_transpose(img).convert('RGB')
            clean.info.clear()
            return jpeg(clean,edge),jpeg(clean,420),when
    except (Image.DecompressionBombError,OSError,ValueError,SyntaxError,TypeError):
        abort(400,'읽을 수 있는 JPG, PNG, WebP 사진을 선택해 주세요.')


def ffmpeg():
    return shutil.which(os.getenv('MOMO_FFMPEG','ffmpeg'))


def movie_bytes(upload,folder):
    exe=ffmpeg()
    if not exe:
        abort(503,'영상에는 Jetson의 FFmpeg가 필요해요.')
    if upload.stream.seek(0,2)>VIDEO_LIMIT:
        abort(413)
    upload.stream.seek(0)
    head=upload.stream.read(12)
    upload.stream.seek(0)
    if head[4:8]==b'ftyp':
        fmt=['-f','mov','-enable_drefs','0','-use_absolute_path','0']
    elif head[:4]==bytes.fromhex('1a45dfa3'):
        fmt=['-f','matroska']
    else:
        abort(400,'MP4, MOV, WebM 동영상을 선택해 주세요.')
    if not WORKER.acquire(blocking=False):
        abort(429,'이전 영상 정리가 끝나면 다시 시도해 주세요.')
    try:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            source=Path(tmp)/'in'
            dest=Path(tmp)/'clean.mp4'
            thumb=Path(tmp)/'frame.jpg'
            upload.save(source)
            def run(*args):
                cmd=[exe,'-nostdin','-v','error','-max_alloc','100663296','-filter_threads','1',
                     '-protocol_whitelist','file','-threads','2',*args]
                return subprocess.run(cmd,timeout=120,cwd=tmp,stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,
                     env={'PATH':os.defpath,'LANG':'C'}).stdout
            stats=run(*fmt,'-i',str(source),'-map','0:V:0','-map','0:a:0?',
                      '-map_metadata','-1','-map_chapters','-1','-sn','-dn','-t','61',
                      '-vf','fps=24,scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1',
                      '-c:v','libx264','-threads','2','-preset','veryfast','-crf','24',
                      '-pix_fmt','yuv420p','-maxrate','2400k','-bufsize','4800k',
                      '-c:a','aac','-ac','2','-b:a','96k','-movflags','+faststart',
                      '-fs',str(24*MIB),'-progress','pipe:1',str(dest))
            times=re.findall(rb'out_time_us=(\d+)',stats)
            duration=max(map(int,times),default=0)/1e6
            if not 0<duration<=60.12 or dest.stat().st_size>=24*MIB:
                abort(400,'60초 이하의 짧은 영상을 선택해 주세요.')
            run('-f','mov','-i',str(dest),'-frames:v','1','-vf','scale=420:-2',str(thumb))
            return dest.read_bytes(),thumb.read_bytes(),max(1,round(duration))
    except (OSError,subprocess.SubprocessError):
        abort(400,'영상을 처리하지 못했어요. 길이와 형식, FFmpeg 설치를 확인해 주세요.')
    finally:
        WORKER.release()


def date_input(raw):
    if not raw:
        return None
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        abort(400,'날짜를 다시 확인해 주세요.')


def add(path,text_value):
    title=text_value(request.form,'title',56)
    note=text_value(request.form,'note',480)
    day=date_input(text_value(request.form,'day',10))
    fallback=date_input(text_value(request.form,'file_day',10)) or date.today().isoformat()
    marks = [request.form.get(field,'0') for field in ('favorite','anniversary')]
    if any(value not in ('0','1') for value in marks):
        abort(400,'좋아하는 추억과 기념일 표시를 확인해 주세요.')
    if marks[1] == '1' and not day:
        abort(400,'기념일의 기준 날짜를 골라 주세요.')
    files=[(key,f) for key in request.files for f in request.files.getlist(key) if f.filename]
    if len(files)>1 or any(k not in ('photo','video') for k,f in files):
        abort(400,'한 번에 한 파일씩 저장해 주세요.')
    thumb=photo=clip=stamp=digest=None
    duration=0
    if files:
        kind,file=files[0]
        if kind=='photo' and file.stream.seek(0,2)>8*MIB:
            abort(413)
        file.stream.seek(0)
        h=hashlib.sha256()
        for block in iter(lambda:file.stream.read(256*1024),b''):
            h.update(block)
        digest=h.hexdigest()
        with connect(path) as db:
            prior=db.execute('SELECT memory FROM media WHERE fingerprint=?',(digest,)).fetchone()
            if prior:
                return jsonify(id=prior[0],duplicate=True)
        if kind=='video':
            clip,thumb,duration=movie_bytes(file,path.parent)
        else:
            photo,thumb,stamp=photo_bytes(file)
    if not (note or photo or clip or (title and marks[1] == '1')):
        abort(400,'메모를 쓰거나 사진, 영상을 올려 주세요.')
    day=day or stamp or fallback
    if not title:
        title=day+' '+('영상' if clip else '사진' if photo else '메모')
    with connect(path,True) as db:
        if db.execute('SELECT COUNT(*) FROM memories').fetchone()[0]>=MAX_MEMORIES:
            abort(409,'추억을 250개까지 보관할 수 있어요.')
        if digest:
            prior=db.execute('SELECT memory FROM media WHERE fingerprint=?',(digest,)).fetchone()
            if prior:
                return jsonify(id=prior[0],duplicate=True)
        total=db.execute('''SELECT COALESCE(sum(COALESCE(length(m.photo),0)+COALESCE(length(m.thumb),0)
                          +COALESCE(length(a.video),0)),0) FROM memories m LEFT JOIN media a ON a.memory=m.id''').fetchone()[0]
        size=sum(len(b) for b in (thumb,photo,clip) if b)
        if total+size>CAP or shutil.disk_usage(path.parent).free<128*MIB+size*3:
            abort(409,'미디어 한도 1 GiB 또는 저장 공간을 확인해 주세요.')
        number=db.execute('INSERT INTO memories(title,note,day,photo,thumb) VALUES(?,?,?,?,?)',
                          (title,note,day,photo,thumb)).lastrowid
        if '1' in marks:
            db.execute('INSERT INTO memory_marks(memory,favorite,anniversary) VALUES(?,?,?)',
                       (number, *map(int, marks)))
        if digest:
            db.execute('INSERT INTO media(memory,fingerprint,video,duration) VALUES(?,?,?,?)',
                       (number,digest,clip,duration))
    return jsonify(id=number,duplicate=False),201


def attach(app,path):
    @app.get('/api/memories/<int:number>/video')
    def watch(number):
        with connect(path) as db:
            row=db.execute('SELECT video FROM media WHERE memory=?',(number,)).fetchone()
            if not row or not row[0]:
                abort(404)
        return send_file(io.BytesIO(row[0]),mimetype='video/mp4',conditional=True,etag=False)
