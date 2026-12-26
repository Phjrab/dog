"""Owner-only media and GLB round trips. HTTPS is mocked and sockets are blocked."""
import base64
import io
import json
from pathlib import Path
import struct
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import archive
import avatar
from server import create_app, DEFAULT_ORIGIN
from store import connect, get, init, issue_pairing, put

MOVIE = Path(__file__).resolve().parent.parent / 'outputs' / 'greeting.mp4'
SECRET = 'offline-test-key-only'
TASK = 'demo_job_1234'
PRIVATE = 'private-camera-caption'


def photo(n=0, size=(120,80)):
    result = io.BytesIO()
    exif = Image.Exif()
    exif[270], exif[306] = PRIVATE, '2024:05:12 12:00:00'
    Image.new('RGB',size,(n*35,90,120)).save(result,format='JPEG',exif=exif)
    return result.getvalue()


def filedata(data,name='original.jpg'):
    return io.BytesIO(data), name


def triangle(change=None, textured=False):
    """A single, non-indexed, self-contained triangle independent of any CAD deliverables."""
    blob = struct.pack('<9f',0,0,0,1,0,0,0,1,0)
    doc = dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],
               nodes=[dict(mesh=0)],meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))])],
               buffers=[dict(byteLength=36)],bufferViews=[dict(buffer=0,byteLength=36,target=34962)],
               accessors=[dict(bufferView=0,componentType=5126,type='VEC3',count=3,
                               min=[0,0,0],max=[1,1,0])])
    if textured:
        texture = photo(1)
        blob += struct.pack('<3H2x6f',0,1,2,0.,0.,1.,0.,0.,1.)+texture
        doc['buffers'][0]['byteLength'] = len(blob)
        blob += b'\0' * (-len(blob)%4)
        doc['bufferViews'].extend([dict(buffer=0,byteOffset=36,byteLength=6,target=34963),
                                   dict(buffer=0,byteOffset=44,byteLength=24,target=34962),
                                   dict(buffer=0,byteOffset=68,byteLength=len(texture))])
        doc['accessors'].extend([dict(bufferView=1,componentType=5123,type='SCALAR',count=3),
                                 dict(bufferView=2,componentType=5126,type='VEC2',count=3)])
        prim = doc['meshes'][0]['primitives'][0]
        prim.update(indices=1,material=0)
        prim['attributes']['TEXCOORD_0'] = 2
        doc.update(images=[dict(bufferView=3,mimeType='image/jpeg')],
                   textures=[dict(source=0)],
                   materials=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))])
    if change:
        change(doc)
    data = json.dumps(doc,separators=(',',':')).encode()
    data += b' ' * (-len(data)%4)
    return (struct.pack('<4sIII4s',b'glTF',2,len(data)+len(blob)+28,len(data),b'JSON') +
            data + struct.pack('<I4s',len(blob),b'BIN\0') + blob)


class Local(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.db = init(self.home)
        # No live credentials or real HTTPS are involved, including on test failures.
        self.replace('socket.socket.connect', side_effect=AssertionError('network forbidden'))
        self.replace('socket.getaddrinfo', side_effect=AssertionError('DNS forbidden'))
        self.https = self.replace('avatar.http.client.HTTPSConnection',
                                  side_effect=AssertionError('unexpected HTTP request'))
        self.app = create_app(self.home,DEFAULT_ORIGIN,self.home)
        self.web = self.app.test_client()
        self.other = self.app.test_client()
        with connect(self.db,True) as tx:
            code = issue_pairing(tx)
        self.call('login',method='post',json={'code':code})

    def replace(self, name, **kwargs):
        mocked = patch(name,**kwargs)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def call(self, route, expected=200, method='get', client=None, headers=None, **kwargs):
        auth = dict(Origin=DEFAULT_ORIGIN, **{'X-Maltese-UI':'1'})
        if headers is not None:
            auth.update(headers)
        res = getattr(client or self.web,method)('/api/'+route,base_url=DEFAULT_ORIGIN,
                                                 headers=auth,**kwargs)
        self.addCleanup(res.close)
        res.request.input_stream.close()
        self.assertEqual(res.status_code,expected,route)
        self.assertIn('no-store',res.headers['Cache-Control'])
        self.assertEqual(res.headers['X-Content-Type-Options'],'nosniff')
        self.assertNotIn(SECRET.encode(),res.data)
        self.assertNotIn(SECRET,str(res.headers))
        return res

    def upload(self, data, status=201):
        return self.call('memories',status,'post',data=data).json

    def state(self):
        return self.call('state').json


class Gallery(Local):
    def test_private_media_and_mutations(self):
        for route in ('memories/1/photo','memories/1/video','avatar','avatar/model'):
            self.call(route,401,client=self.other)
        for route in ('memories','memories/1/edit','avatar/create','avatar/import',
                      'avatar/refresh','avatar/delete'):
            self.call(route,401,'post',client=self.other)
            self.call(route,403,'post',headers={'Origin':'https://example.invalid'})
            self.call(route,403,'post',headers={'X-Maltese-UI':''})
        self.call('memories/1',401,'delete',client=self.other)
        self.call('memories/1',403,'delete',headers={'Origin':'https://example.invalid'})
        self.https.assert_not_called()

    def test_photo_exif_duplicate_edit_and_delete(self):
        content = photo()
        first = self.upload(dict(photo=filedata(content,'local-only.jpg'),file_day='2021-01-02'))
        self.assertFalse(first['duplicate'])
        num = first['id']
        route = f'memories/{num}'
        duplicate = self.upload(dict(photo=filedata(content),note='different note'),200)
        self.assertEqual(duplicate,dict(id=num,duplicate=True))
        self.assertEqual(len(self.state()['memories']),1)
        card = self.state()['memories'][0]
        self.assertEqual(card['day'],'2024-05-12')
        self.assertNotIn('local-only',str(card))
        for suffix in ('/photo','/photo?size=small'):
            image = self.call(route+suffix)
            self.assertEqual(image.mimetype,'image/jpeg')
            self.assertNotIn(PRIVATE.encode(),image.data)
            with Image.open(io.BytesIO(image.data)) as clean:
                self.assertFalse(clean.getexif())
        self.call(route+'/video',404)
        self.call('recall',method='post',json=dict(id=num))
        self.assertEqual(self.state()['highlight'],str(num))
        edit = dict(title='여름 휴가',note='개울가에서',day='2025-08-23')
        for invalid in (dict(day='2024-02-31'),dict(title=' '),dict(note='가'*481)):
            self.call(route+'/edit',400,'post',json={**edit,**invalid})
        self.call(route+'/edit',method='post',json=edit)
        state = self.state()
        self.assertEqual(state['message'],'')
        self.assertEqual({k:state['memories'][0][k] for k in edit},edit)
        self.call(route,method='delete')
        self.call(route+'/photo',404)
        self.call(route,404,'delete')
        self.call(route+'/edit',404,'post',json=edit)
        with connect(self.db) as tx:
            self.assertEqual(tx.execute('SELECT COUNT(*) FROM media').fetchone()[0],0)
        self.assertFalse(self.upload(dict(photo=filedata(content)))['duplicate'])

    def test_media_validation_and_storage_limits(self):
        self.upload({'unknown':filedata(photo())},400)
        self.upload({'photo':[filedata(photo()),filedata(photo(1))]},400)
        self.upload({'photo':filedata(b'broken')},400)
        self.upload({'note':'x','day':'2024-02-31'},400)
        with patch('archive.ffmpeg',return_value=None):
            self.upload({'video':filedata(b'broken','v.mp4')},503)
        with patch('archive.ffmpeg',return_value='test-only'), patch('archive.subprocess.run') as proc:
            self.upload({'video':filedata(b'not a video','v.mp4')},400)
            proc.assert_not_called()
        with patch('archive.CAP',1):
            self.upload({'photo':filedata(photo())},409)
        with patch('archive.shutil.disk_usage',return_value=Mock(free=0)):
            self.upload({'note':'글'},409)
        self.assertEqual(self.state()['memories'],[])

    def video_roundtrip(self, data):
        result = self.upload(dict(video=filedata(data,'private-path.mp4'),file_day='2022-11-03'))
        route = f"memories/{result['id']}"
        duplicate = self.upload(dict(video=filedata(data,'again.mov')),200)
        self.assertTrue(duplicate['duplicate'])
        card = self.state()['memories'][0]
        self.assertGreater(card['duration'],0)
        self.assertEqual(card['day'],'2022-11-03')
        self.call(route+'/photo',404)
        self.assertEqual(self.call(route+'/photo?size=small').mimetype,'image/jpeg')
        full = self.call(route+'/video')
        self.assertEqual(full.mimetype,'video/mp4')
        self.assertEqual(full.data[4:8],b'ftyp')
        length = len(full.data)
        partial = self.call(route+'/video',206,headers={'Range':'bytes=4-7'})
        self.assertEqual(partial.data,b'ftyp')
        self.assertEqual(partial.headers['Content-Range'],f'bytes 4-7/{length}')
        self.call(route+'/video',416,headers={'Range':f'bytes={length+1}-'})
        self.call(route+'/video',401,client=self.other,headers={'Range':'bytes=0-4'})
        self.call(route,method='delete')
        self.call(route+'/video',404)
        self.call(route+'/photo?size=small',404)
        self.assertFalse(self.state()['memories'])

    def test_video_range_without_encoder(self):
        # Synthetic local bytes exercise the storage/HTTP layer even without FFmpeg.
        with patch('archive.movie_bytes',return_value=(b'0000ftyp00000000',photo(),7)) as encode:
            self.video_roundtrip(b'synthetic upload')
            encode.assert_called_once()

    @unittest.skipUnless(MOVIE.is_file() and archive.ffmpeg(), 'Requires local greeting.mp4 and FFmpeg')
    def test_real_transcoding(self):
        self.video_roundtrip(MOVIE.read_bytes())


class Avatar(Local):
    def key(self,mode=0o600):
        key = self.home/'meshy.key'
        key.write_text(SECRET,encoding='ascii')
        key.chmod(mode)
        return key

    def update(self,**fields):
        with connect(self.db,True) as db:
            put(db,**fields)

    def allow(self):
        self.update(avatar_until=int(time.time())+300)

    def create(self,n=1,expected=200,consent='meshy-paid',pictures=None):
        form = {'consent':consent}
        if pictures is None:
            pictures = [photo(i) for i in range(n)]
        if pictures:
            form['views']=[filedata(item,f'private-{i}.jpg') for i,item in enumerate(pictures)]
        return self.call('avatar/create',expected,'post',data=form).json

    def load(self,blob,expected=200):
        return self.call('avatar/import',expected,'post',
                         data={'model':filedata(blob,'dog.glb')}).json

    def replies(self,*bodies):
        connections = []
        for body in bodies:
            conn = Mock()
            response = conn.getresponse.return_value
            if isinstance(body,Exception):
                conn.getresponse.side_effect = body
            else:
                response.status = body if type(body) is int else 200
                response.read.return_value = body if isinstance(body,bytes) else json.dumps(body).encode()
            connections.append(conn)
        self.https.side_effect = iter(connections)
        return connections

    def test_local_model_without_key_and_deletion(self):
        self.call('avatar/model',404)
        data = triangle()
        state = self.load(data)
        self.assertEqual(state['state'],'ready')
        self.assertFalse(state['key'])
        res = self.call('avatar/model')
        self.assertEqual(res.mimetype,'model/gltf-binary')
        self.assertIn('attachment',res.headers['Content-Disposition'])
        self.assertEqual(res.data,data)
        self.call('avatar/model',401,client=self.other)
        self.call('avatar/delete',method='post')
        self.assertFalse(self.call('avatar').json['ready'])
        self.call('avatar/model',404)
        self.https.assert_not_called()

    def test_broken_models_do_not_replace_saved_triangle(self):
        valid = triangle()
        self.load(valid)
        cases = {
            'empty': b'', 'truncated':valid[:-1], 'magic':b'BAD!'+valid[4:],
            'external buffer':triangle(lambda d:d['buffers'][0].update(uri='https://example.invalid/b.bin')),
            'external image':triangle(lambda d:d.update(images=[dict(uri='texture.jpg')])),
            'cycle':triangle(lambda d:d['nodes'][0].update(children=[0])),
            'missing child':triangle(lambda d:d['nodes'][0].update(children=[72])),
            'overrun':triangle(lambda d:d['bufferViews'][0].update(byteLength=40)),
            'unsupported animation':triangle(lambda d:d.update(animations=[{}])),
            'missing mesh':triangle(lambda d:d['nodes'][0].update(mesh=8)),
            'missing view':triangle(lambda d:d['accessors'][0].update(bufferView=3)),
            'incorrect count':triangle(lambda d:d['accessors'][0].update(count=999)),
            'missing position':triangle(lambda d:d['meshes'][0]['primitives'][0]['attributes'].update(POSITION=7)),
        }
        for label,blob in cases.items():
            with self.subTest(case=label):
                self.load(blob,400)
                self.assertEqual(self.call('avatar/model').data,valid)
        self.https.assert_not_called()

    def test_indexed_textured_triangle_and_invalid_data(self):
        valid = triangle(textured=True)
        self.load(valid)
        start = struct.unpack_from('<I',valid,12)[0]+28
        invalid = bytearray(valid)
        struct.pack_into('<H',invalid,start+36,3)
        self.load(bytes(invalid),400)
        invalid = bytearray(valid)
        struct.pack_into('<f',invalid,start,float('nan'))
        self.load(bytes(invalid),400)
        for change in [
                lambda d:d['images'][0].update(bufferView=-1),
                lambda d:d['bufferViews'][3].update(byteLength=len(photo(1))-30),
                lambda d:d['textures'][0].update(source=2),
                lambda d:d['materials'][0]['pbrMetallicRoughness']['baseColorTexture'].update(index=4),
                lambda d:d['accessors'][0].update(byteOffset=4),
                lambda d:d['bufferViews'][0].update(byteStride=8),
                lambda d:d['nodes'][0].update(mesh=True),
                lambda d:d['scenes'][0].update(nodes=[2]),
        ]:
            self.load(triangle(change,textured=True),400)
        self.assertEqual(self.call('avatar/model').data,valid)
        self.https.assert_not_called()

    def test_local_authority_before_paid_request(self):
        self.allow()
        self.create(expected=409)  # No key.
        path = self.key(0o644)
        self.assertFalse(self.call('avatar').json['key'])
        self.create(expected=409)
        path.chmod(0o600)
        self.create(expected=400,consent='')
        self.create(expected=400,consent='other')
        self.create(0,400)
        self.create(5,400)
        self.create(expected=400,pictures=[photo(),photo()])
        self.create(expected=400,pictures=[photo(size=(10,10))])
        self.create(expected=400,pictures=[b'broken'])
        self.assertTrue(self.call('avatar').json['permitted'])
        self.update(avatar_until=int(time.time())-1)
        self.create(expected=409)
        self.allow()
        self.call('revoke-others',method='post')
        self.create(expected=409)
        self.call('avatar/allow',404,'post')
        self.https.assert_not_called()

    def test_one_to_four_explicitly_selected_clean_images(self):
        self.key()
        self.upload(dict(photo=filedata(photo(5)),note='not-selected'))
        for n in range(1,5):
            with self.subTest(views=n):
                self.allow()
                api, poll, cdn = self.replies({'result':TASK},
                    dict(id=TASK,status='SUCCEEDED',model_urls={'glb':'https://assets.meshy.ai/out.glb?token=test'}),
                    triangle())
                state = self.create(n)
                self.assertFalse(state['permitted'])
                self.assertEqual(state['state'],'running')
                self.assertNotIn(TASK,str(state))
                self.create(n,409)
                self.load(triangle(),409)
                self.call('avatar/delete',409,'post')
                method,route,body,headers = api.request.call_args.args
                self.assertEqual((method,route),('POST',avatar.TASK))
                self.assertEqual(headers['Authorization'],'Bearer '+SECRET)
                for private in (SECRET, 'not-selected', 'private-', 'original.jpg'):
                    self.assertNotIn(private.encode(),body)
                encoded = json.loads(body)['image_urls']
                self.assertEqual(len(encoded),n)
                for value in encoded:
                    mimetype,raw = value.split(',',1)
                    self.assertEqual(mimetype,'data:image/jpeg;base64')
                    clean = base64.b64decode(raw,validate=True)
                    self.assertNotIn(PRIVATE.encode(),clean)
                    with Image.open(io.BytesIO(clean)) as im:
                        self.assertEqual(im.format,'JPEG')
                        self.assertFalse(im.getexif())
                ready = self.call('avatar/refresh',method='post').json
                self.assertEqual(ready['state'],'ready')
                self.assertEqual(ready['progress'],100)
                self.assertEqual(self.call('avatar/model').data,triangle())
                self.assertEqual(poll.request.call_args.args[1],avatar.TASK+'/'+TASK)
                self.assertEqual(cdn.request.call_args.args[1],'/out.glb?token=test')
                self.assertNotIn('Authorization',cdn.request.call_args.args[3])
                self.assertNotIn(SECRET,str(cdn.request.call_args))
                self.assertEqual([a.args[0] for a in self.https.call_args_list[-3:]],
                                 [avatar.API,avatar.API,avatar.CDN])
                for conn in (api,poll,cdn):
                    conn.close.assert_called_once()
                self.assertNotIn(TASK,str(self.state()))
                self.call('avatar/delete',method='post')
        self.assertEqual(self.https.call_count,12)

    def test_timeout_does_not_retry_or_reuse_permission(self):
        self.key()
        self.allow()
        self.replies(TimeoutError())
        self.create(expected=502)
        state = self.call('avatar').json
        self.assertEqual(state['state'],'uncertain')
        self.assertFalse(state['permitted'])
        self.create(expected=409)
        self.call('avatar/refresh',method='post')
        self.assertEqual(self.https.call_count,1)

    def test_progress_throttle_and_cancelled_job(self):
        self.key()
        self.allow()
        self.replies({'result':TASK},dict(id=TASK,status='IN_PROGRESS',progress=57),
                     dict(id=TASK,status='CANCELED'))
        self.create()
        self.assertEqual(self.call('avatar/refresh',method='post').json['progress'],57)
        self.call('avatar/refresh',method='post')
        self.assertEqual(self.https.call_count,2)
        self.update(avatar_polled=0)
        state = self.call('avatar/refresh',method='post').json
        self.assertEqual(state['state'],'failed')
        self.assertFalse(state['ready'])
        self.assertEqual(self.https.call_count,3)

    def test_external_result_must_be_private_and_self_contained(self):
        self.key()
        self.allow()
        self.replies({'result':TASK},dict(id=TASK,status='SUCCEEDED',
                     model_urls={'glb':'https://example.invalid/out.glb'}))
        self.create()
        self.call('avatar/refresh',502,'post')
        self.assertEqual(self.https.call_count,2)
        self.update(avatar_polled=0)
        self.replies(dict(id=TASK,status='SUCCEEDED',
                     model_urls={'glb':'https://assets.meshy.ai/out.glb'}), b'not a GLB')
        self.call('avatar/refresh',502,'post')
        self.call('avatar/model',404)
        self.assertEqual(self.https.call_count,4)

    def test_transport_rejects_redirect_and_wrong_credentials_destination(self):
        with self.assertRaises(avatar.ModelError):
            avatar.exchange(avatar.CDN,'/file.glb',key=SECRET)
        self.https.assert_not_called()
        conn, = self.replies(302)
        with self.assertRaises(avatar.ModelError):
            avatar.download('https://assets.meshy.ai/file.glb')
        conn.close.assert_called_once()
        self.assertEqual(self.https.call_count,1)


if __name__ == '__main__':
    unittest.main()
