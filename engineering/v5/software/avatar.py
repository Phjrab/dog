"""Optional paid multi-view reconstruction. Only selected, metadata-free JPEGs may leave."""
import argparse
import base64
from getpass import getpass
import http.client
import io
import json
import os
import re
import secrets
import stat
import struct
import threading
import time
from urllib.parse import urlsplit

from flask import abort, jsonify, request, Response
from PIL import Image
from archive import MIB, photo_bytes
from store import connect, get, init, put

API='api.meshy.ai'
CDN='assets.meshy.ai'
TASK='/openapi/v1/multi-image-to-3d'
MAX=32*MIB
JOB_LOCK=threading.Lock()


class ModelError(ValueError):
    pass


def read_key(path):
    key=path.with_name('meshy.key')
    try:
        info=key.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or info.st_mode&0o077 or info.st_size>512):
            return ''
        text=key.read_text('ascii').strip()
        return text if re.fullmatch(r'[!-~]{8,500}',text) else ''
    except (OSError,UnicodeError):
        return ''


def exchange(host,route,method='GET',payload=None,key=None):
    # Exact origins only. No HTTP redirects, environment proxies or credentials on the CDN.
    if host not in (API,CDN) or (key and host!=API) or not route.startswith('/'):
        raise ModelError()
    cap=MAX if host==CDN else MIB
    headers={'Accept':'application/octet-stream' if host==CDN else 'application/json'}
    if key:
        headers['Authorization']='Bearer '+key
    if payload is not None:
        headers['Content-Type']='application/json'
    conn=http.client.HTTPSConnection(host,timeout=35)
    try:
        conn.request(method,route,json.dumps(payload).encode() if payload else None,headers)
        r=conn.getresponse()
        if not 200<=r.status<300:
            raise ModelError()
        data=r.read(cap+1)
        if len(data)>cap:
            raise ModelError()
        if host==CDN:
            return data
        result=json.loads(data)
        if not isinstance(result,dict):
            raise ModelError()
        return result
    finally:
        conn.close()


def validate_glb(data):
    """Bounded, self-contained static glTF 2.0 subset, including actual index data."""
    import math

    def require(condition):
        if not condition:
            raise ModelError()

    def integer(value,minimum=0):
        require(type(value) is int and value>=minimum)
        return value

    def item(table,index):
        require(integer(index)<len(table))
        return table[index]

    def entries(key,limit,required=False):
        table=doc.get(key,[])
        require(type(table) is list and int(required)<=len(table)<=limit)
        require(all(type(record) is dict for record in table))
        return table

    def fields(pairs):
        result={}
        for key,value in pairs:
            require(key not in result and key.lower() not in ('uri','__proto__','prototype','constructor'))
            result[key]=value
        return result

    def walk(value,depth=0):
        require(depth<48)
        if type(value) is dict:
            for child in value.values():
                walk(child,depth+1)
        elif type(value) is list:
            for child in value:
                walk(child,depth+1)
        elif type(value) is float:
            require(math.isfinite(value))

    try:
        require(32<=len(data)<=MAX)
        magic,version,total,n,tag=struct.unpack_from('<4sIII4s',data)
        require((magic,version,total,tag)==(b'glTF',2,len(data),b'JSON') and n<2*MIB and n%4==0)
        doc=json.loads(data[20:20+n].decode('utf8'),object_pairs_hook=fields)
        size,tag=struct.unpack_from('<I4s',data,20+n)
        require(tag==b'BIN\0' and size%4==0 and 28+n+size==total and doc['asset']['version']=='2.0')
        walk(doc)
        require(not doc.get('extensionsRequired') and not doc.get('animations') and not doc.get('skins'))
        length=integer(entries('buffers',1,True)[0]['byteLength'],1)
        require(0<=size-length<=3)
        blob=memoryview(data)[28+n:28+n+length]
        # Avoid one Python tuple per vertex/index on large reconstructions.
        # NumPy is optional for GLB import and is loaded only on demand.
        np=None
        if length>=MIB//2:
            try:
                import numpy as np
            except ImportError:
                pass
        meshes=entries('meshes',256,True)
        nodes=entries('nodes',512,True)
        views=entries('bufferViews',8192,True)
        accessors=entries('accessors',8192,True)
        materials=entries('materials',512)
        textures=entries('textures',256)
        images=entries('images',256)
        samplers=entries('samplers',256)
        scenes=entries('scenes',512,True)
        selected=item(scenes,doc.get('scene',0))
        seen=set()
        for node in nodes:
            if 'mesh' in node:
                item(meshes,node['mesh'])
            require('skin' not in node and not node.get('weights'))
            require('EXT_mesh_gpu_instancing' not in node.get('extensions',{}))
            require(type(node.get('children',[])) is list)
            for child in node.get('children',[]):
                item(nodes,child)
                require(child not in seen)
                seen.add(child)
            for key,count in (('matrix',16),('translation',3),('scale',3),('rotation',4)):
                if key in node:
                    vector=node[key]
                    require(type(vector) is list and len(vector)==count and
                            all(type(x) in (int,float) for x in vector))
        def traverse(index,depth=0):
            require(depth<48)
            geometry='mesh' in nodes[index]
            for child in nodes[index].get('children',[]):
                geometry|=traverse(child,depth+1)
            return geometry
        visible=[traverse(i) for i in range(len(nodes))]
        for scene in scenes:
            roots=scene.get('nodes',[])
            require(type(roots) is list and len(roots)<=len(nodes))
            for index in roots:
                item(nodes,index)
                require(index not in seen)
            require(len(set(roots))==len(roots))
        require(any(visible[i] for i in selected.get('nodes',[])))
        for view in views:
            require(integer(view['buffer'])==0)
            start=integer(view.get('byteOffset',0))
            require(start+integer(view['byteLength'],1)<=length)
            if 'byteStride' in view:
                stride=integer(view['byteStride'],4)
                require(stride<=252 and stride%4==0)
        # glTF 2.0 §3.6.2.4. The last element need not include trailing stride padding.
        codes={5120:'b',5121:'B',5122:'h',5123:'H',5125:'I',5126:'f'}
        dimensions={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
        total_count=0
        spans=[]
        for attr in accessors:
            require('sparse' not in attr)
            view=item(views,attr['bufferView'])
            count=integer(attr['count'],1)
            total_count+=count
            require(count<=2_000_000 and total_count<=5_000_000)
            code=codes[integer(attr['componentType'])]
            unit=struct.calcsize('<'+code)
            width=unit*dimensions[attr['type']]
            stride=view.get('byteStride',width)
            offset=integer(attr.get('byteOffset',0))
            start=view.get('byteOffset',0)+offset
            require(offset%unit==0 and start%unit==0 and stride>=width)
            extent=(count-1)*stride+width
            require(offset+extent<=view['byteLength'])
            spans.append((start,start+extent,code))
            if code=='f' and np is not None:
                # Keep the temporary boolean mask <= 256 KiB, even with interleaving.
                values=np.ndarray((count,dimensions[attr['type']]),dtype='<f4',
                                  buffer=blob,offset=start,strides=(stride,unit))
                for first in range(0,count,65536):
                    require(np.isfinite(values[first:first+65536]).all())
            elif code=='f':
                unpack=struct.Struct('<'+code*dimensions[attr['type']]).unpack_from
                for pos in range(start,start+extent,stride):
                    require(all(map(math.isfinite,unpack(blob,pos))))
        maxima={}
        costs=[]
        for mesh in meshes:
            require(type(mesh['primitives']) is list and len(mesh['primitives'])>0)
            positions=drawn=0
            for prim in mesh['primitives']:
                attrs=prim['attributes']
                position=item(accessors,attrs['POSITION'])
                require(position['type']=='VEC3' and position['componentType']==5126)
                vertices=position['count']
                for ref in attrs.values():
                    require(item(accessors,ref)['count']==vertices)
                require(not prim.get('targets'))
                if 'material' in prim:
                    item(materials,prim['material'])
                elements=vertices
                if 'indices' in prim:
                    ref=prim['indices']
                    idx=item(accessors,ref)
                    require(idx['type']=='SCALAR' and idx['componentType'] in (5121,5123,5125))
                    require('byteStride' not in views[idx['bufferView']])
                    if ref not in maxima:
                        start,end,code=spans[ref]
                        if np is not None:
                            maxima[ref]=int(np.frombuffer(blob[start:end],dtype='<'+code).max())
                        else:
                            maxima[ref]=max(v[0] for v in struct.iter_unpack('<'+code,blob[start:end]))
                    require(maxima[ref]<vertices)
                    elements=idx['count']
                mode=integer(prim.get('mode',4))
                require(mode<=6 and (mode!=4 or elements%3==0))
                positions+=vertices
                drawn+=elements
            costs.append((positions,drawn,len(mesh['primitives'])))
        # Geometry shared across nodes is transformed per instance by the visual rig.
        # Count the expanded workload as well as the compact file's accessor totals.
        instances=[costs[node['mesh']] for node in nodes if 'mesh' in node]
        require(instances and sum(p for p,_,_ in instances)<=2_000_000
                and sum(e for _,e,_ in instances)<=5_000_000
                and sum(c for _,_,c in instances)<=4096)
        for texture in textures:
            item(images,texture['source'])
            if 'sampler' in texture:
                item(samplers,texture['sampler'])
        for material in materials:
            for block in (material,material.get('pbrMetallicRoughness',{})):
                for name,info in block.items():
                    if name.endswith('Texture'):
                        item(textures,info['index'])
        pixels=0
        formats={'image/jpeg':'JPEG','image/png':'PNG','image/webp':'WEBP'}
        for image in images:
            view=item(views,image['bufferView'])
            start=view.get('byteOffset',0)
            require('byteStride' not in view)
            encoded=io.BytesIO(blob[start:start+view['byteLength']])
            with Image.open(encoded,formats=[formats[image['mimeType']]]) as im:
                pixels+=im.width*im.height
                require(pixels<=32_000_000 and max(im.size)<=4096 and not getattr(im,'is_animated',False))
                if im.format=='PNG':
                    im.verify()
                else:
                    im.load()  # JPEG verification alone does not decode a truncated scan.
        return data
    except (ValueError,KeyError,IndexError,TypeError,struct.error,AttributeError,OverflowError,
            RecursionError,OSError,Image.DecompressionBombError,SyntaxError) as exc:
        raise ModelError() from exc


def download(url):
    dest=urlsplit(url)
    if (dest.scheme!='https' or dest.netloc!=CDN or not dest.path.endswith('.glb')
            or dest.fragment or not dest.path.startswith('/') or '\\' in url):
        raise ModelError()
    return validate_glb(exchange(CDN,dest.path+('?'+dest.query if dest.query else '')))


def summary(db):
    """Read frequently polled metadata without touching the multi-MiB model."""
    row=db.execute('SELECT revision,rig FROM avatar_rig WHERE id=1').fetchone()
    if not row:
        return dict(revision='', rig=None)
    return dict(revision=row[0], rig=json.loads(row[1]) if row[1] else None)


def _status(path,db):
    info=summary(db)
    return dict(state=get(db,'avatar_state','idle'),progress=int(get(db,'avatar_progress',0)),
                ready=bool(info['revision']),key=bool(read_key(path)),
                permitted=time.time()<int(get(db,'avatar_until',0)),**info)


def status(path):
    with connect(path) as db:
        return _status(path,db)


def valid_rig(rig):
    """Normalized visual landmarks only. No motor poses or calibration."""
    def number(value,lo,hi):
        return type(value) in (int,float) and lo<=value<=hi

    def point(coords):
        return type(coords) is list and len(coords)==3 and all(number(x,0,1) for x in coords)

    return (isinstance(rig,dict) and set(rig)=={'front','neck','tail','headSize','tailSize'}
            and rig['front'] in ('+z','-z','+x','-x')
            and point(rig['neck']) and (rig['tail'] is None or point(rig['tail']))
            and number(rig['headSize'],.4,2.5) and number(rig['tailSize'],.4,2.5))


def create(path):
    if request.form.get('consent')!='meshy-paid':
        abort(400,'외부 전송 및 과금 동의가 필요해요.')
    files=request.files.getlist('views')
    if not 1<=len(files)<=4 or not all(f.filename for f in files):
        abort(400,'정면부터 최대 네 장을 선택하세요.')
    key=read_key(path)
    if not key:
        abort(409,'Jetson에 Meshy 키를 설정해 주세요.')
    parts=[photo_bytes(f,edge=1280,minimum=32)[0] for f in files]
    if len(set(parts))!=len(parts):
        abort(400,'중복된 사진을 빼고 서로 다른 각도를 골라 주세요.')
    with connect(path,True) as db:
        if get(db,'avatar_state') in ('running','sending') or time.time()>=int(get(db,'avatar_until',0)):
            abort(409,'Jetson에서 1회 생성 권한을 확인하세요.')
        put(db,avatar_until=0,avatar_state='sending',avatar_progress=0,avatar_task='')
    payload={'image_urls':['data:image/jpeg;base64,'+base64.b64encode(pic).decode() for pic in parts],
             'ai_model':'meshy-7.5','geometry_resolution':'standard','should_texture':True,
             'texture_resolution':'2k','should_remesh':True,'target_polycount':30000,'target_formats':['glb']}
    result=exchange(API,TASK,'POST',payload,key).get('result','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{8,96}',result):
        raise ModelError()
    with connect(path,True) as db:
        put(db,avatar_task=result,avatar_state='running',avatar_polled=0)


def save(path,model):
    with connect(path,True) as db:
        db.execute('INSERT OR REPLACE INTO avatar(id,model) VALUES(1,?)',(model,))
        db.execute('INSERT OR REPLACE INTO avatar_rig(id,revision,rig) VALUES(1,?,NULL)',
                   (secrets.token_hex(12),))
        put(db,avatar_state='ready',avatar_progress=100,avatar_task='',avatar_until=0)


def poll(path):
    key=read_key(path)
    if not key:
        abort(409)
    with connect(path,True) as db:
        if get(db,'avatar_state')!='running' or time.time()-float(get(db,'avatar_polled',0))<5:
            return
        result=get(db,'avatar_task')
        put(db,avatar_polled=time.time())
    reply=exchange(API,TASK+'/'+result,key=key)
    if reply.get('id')!=result:
        raise ModelError()
    phase=reply.get('status')
    if phase=='SUCCEEDED':
        save(path,download(reply['model_urls']['glb']))
    elif phase in ('FAILED','CANCELED','CANCELLED','EXPIRED'):
        with connect(path,True) as db:
            put(db,avatar_state='failed',avatar_progress=0,avatar_task='')
    elif phase in ('PENDING','IN_PROGRESS','QUEUED'):
        with connect(path,True) as db:
            put(db,avatar_progress=max(0,min(99,int(reply.get('progress',0)))))
    else:
        raise ModelError()


def attach(app,path):
    with connect(path,True) as db:
        db.execute('CREATE TABLE IF NOT EXISTS avatar(id INTEGER PRIMARY KEY,model BLOB NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS avatar_rig(
            id INTEGER PRIMARY KEY REFERENCES avatar(id) ON DELETE CASCADE,
            revision TEXT NOT NULL, rig TEXT)''')
        # Existing households may have an R3–R6 model. Keep its bytes in place.
        db.execute('INSERT OR IGNORE INTO avatar_rig(id,revision) SELECT id,? FROM avatar WHERE id=1',
                   (secrets.token_hex(12),))

    @app.get('/api/avatar')
    def avatar_state():
        return jsonify(status(path))

    @app.get('/api/avatar/model')
    def avatar_model():
        with connect(path) as db:
            versions=request.args.getlist('v')
            if versions:
                current=db.execute('SELECT revision FROM avatar_rig WHERE id=1').fetchone()
                if not current:
                    abort(404)
                if versions!=[current[0]]:
                    abort(409,'3D 모델이 바뀌었어요. 새 모델을 불러와 주세요.')
            row=db.execute('SELECT model FROM avatar WHERE id=1').fetchone()
        if not row:
            abort(404)
        return Response(row[0],mimetype='model/gltf-binary',
                        headers={'Content-Disposition':'attachment; filename="momo.glb"'})

    @app.post('/api/avatar/rig')
    def avatar_rig():
        request.max_content_length=4096
        try:
            data=request.get_json(silent=True)
        except RecursionError:
            abort(400,'관절 설정 형식을 확인해 주세요.')
        if (not isinstance(data,dict) or set(data)!={'revision','rig'}
                or type(data['revision']) is not str
                or (data['rig'] is not None and not valid_rig(data['rig']))):
            abort(400,'관절 방향과 위치, 범위를 확인해 주세요.')
        if not re.fullmatch('[a-f0-9]{24}',data['revision']):
            abort(409,'새로고침하고 현재 3D 모델을 확인해 주세요.')
        rig=json.dumps(data['rig'],separators=(',',':')) if data['rig'] is not None else None
        with connect(path,True) as db:
            updated=db.execute('UPDATE avatar_rig SET rig=? WHERE id=1 AND revision=?',
                               (rig,data['revision']))
            if not updated.rowcount:
                abort(409,'다른 모델로 바뀌었어요. 새로고침하고 관절 위치를 확인해 주세요.')
            return jsonify(_status(path,db))

    @app.post('/api/avatar/<action>')
    def avatar_action(action):
        if not JOB_LOCK.acquire(blocking=False):
            abort(429,'이전 요청을 처리하고 있어요.')
        try:
            if action=='create':
                create(path)
            elif action=='refresh':
                poll(path)
            elif action in ('import','delete'):
                if status(path)['state'] in ('running','sending'):
                    abort(409,'진행 중인 작업을 먼저 확인해 주세요.')
                if action=='import':
                    file=request.files.get('model')
                    if not file:
                        abort(400)
                    try:
                        save(path,validate_glb(file.read(MAX+1)))
                    except ModelError:
                        abort(400,'외부 참조가 없는 32 MiB 이하 정적 GLB 2.0을 선택하세요.')
                else:
                    with connect(path,True) as db:
                        db.execute('DELETE FROM avatar')
                        put(db,avatar_state='idle',avatar_task='',avatar_progress=0,avatar_until=0)
            else:
                abort(404)
            return jsonify(status(path))
        except (http.client.HTTPException,OSError,ValueError,KeyError,TypeError,OverflowError):
            if action=='create':
                with connect(path,True) as db:
                    put(db,avatar_state='uncertain')
                abort(502,'자동 재요청하지 않습니다. Meshy에서 작업 접수와 과금을 먼저 확인하세요.')
            abort(502,'결과를 확인하지 못했어요. Meshy 작업 상태와 GLB 규격을 확인하세요.')
        finally:
            JOB_LOCK.release()


def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=('key','allow','lock','forget-job','status'))
    args=cli.parse_args()
    path=init()
    if args.command=='key':
        secret=getpass('Meshy API key (화면에 표시되지 않음) ').strip()
        if not re.fullmatch(r'[!-~]{8,500}',secret):
            raise SystemExit('키 형식을 확인하세요.')
        dest=path.with_name('meshy.key')
        with dest.with_suffix('.new').open('x',encoding='ascii') as f:
            f.write(secret)
        dest.with_suffix('.new').replace(dest)
    with connect(path,True) as db:
        if args.command=='allow':
            if not read_key(path) or get(db,'avatar_state') in ('sending','running'):
                raise SystemExit('키와 기존 작업을 먼저 확인하세요.')
            put(db,avatar_until=int(time.time())+600)
            print('연결 기기 중 하나에 10분 내 유료 변환 1회 허용')
        elif args.command in ('key','lock'):
            put(db,avatar_until=0)
        elif args.command=='forget-job':
            put(db,avatar_until=0,avatar_task='',avatar_state='idle',avatar_progress=0)
            print('로컬 조회만 중지합니다. Meshy 작업은 취소되거나 삭제되지 않습니다.')
        else:
            print(get(db,'avatar_state','idle'),get(db,'avatar_task',''))


if __name__=='__main__':
    main()
