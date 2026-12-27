"""Local place painting, persistence and household authorization."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, ImageOps

import places
from server import create_app, DEFAULT_ORIGIN
from store import connect, init, issue_pairing


HERE = Path(__file__).parent


class Places(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = root.name
        self.path = init(root.name)
        self.app = create_app(root.name, DEFAULT_ORIGIN)
        self.options = dict(base_url=DEFAULT_ORIGIN, headers={'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'})
        self.client = self.app.test_client()
        with connect(self.path, True) as db:
            pin = issue_pairing(db)
        self.assertEqual(200, self.client.post('/api/login', json={'code':pin}, **self.options).status_code)
        block = patch('socket.create_connection', side_effect=AssertionError('unexpected network call'))
        self.offline = block.start()
        self.addCleanup(block.stop)

    def state(self):
        return self.client.get('/api/state', **self.options).json

    def post(self, endpoint, fields, expected=200):
        result = self.client.post('/api/place'+endpoint, data=fields, **self.options)
        result.request.input_stream.close()
        self.assertEqual(expected, result.status_code, result.json if result.is_json else '')
        return result

    def render(self, photo, expected=200):
        return self.post('/render', {'photo':(io.BytesIO(photo), 'private-label.jpg')}, expected)

    def save(self, body, rev='default', expected=200):
        fields = {'revision':rev,'art':(io.BytesIO(body), 'place.jpg')}
        return self.post('', fields, expected).json

    def clear(self, rev, expected=200):
        result = self.client.delete('/api/place', json={'revision':rev}, **self.options)
        self.assertEqual(expected, result.status_code)
        return result.json

    def test_preview_is_local_distinct_and_temporary(self):
        raw = (HERE/'examples'/'dog1.jpg').read_bytes()
        initial = self.state()
        preview = self.render(raw)
        self.assertEqual('image/jpeg', preview.mimetype)
        self.assertIn('no-store', preview.headers.get('Cache-Control',''))
        with Image.open(io.BytesIO(preview.data)) as art, Image.open(io.BytesIO(raw)) as original:
            self.assertEqual(('RGB', places.SIZE), (art.mode,art.size))
            self.assertFalse(art.getexif())
            same_crop = ImageOps.fit(original, places.SIZE, method=Image.Resampling.LANCZOS)
            self.assertIsNotNone(ImageChops.difference(art, same_crop).getbbox())
        self.assertEqual(initial['place'], self.state()['place'])
        self.assertEqual(404, self.client.get('/api/place/image?v=default', **self.options).status_code)
        saved = self.save(preview.data)
        self.assertTrue(saved['custom'])
        self.assertEqual(saved, self.state()['place'])
        self.assertEqual(initial['memories'], self.state()['memories'])
        self.assertEqual(initial['cover']['revision'], self.state()['cover']['revision'])
        url = '/api/place/image?v='+saved['revision']
        self.assertEqual(401, self.app.test_client().get(url, **self.options).status_code)
        reloaded = create_app(self.root, DEFAULT_ORIGIN)
        with connect(self.path) as db:
            self.assertEqual(saved, places.state(db))
        self.assertEqual(401, reloaded.test_client().get(url, **self.options).status_code)
        output = self.client.get(url, **self.options)
        self.assertEqual(200, output.status_code)
        self.assertIn('no-store', output.headers.get('Cache-Control',''))
        self.assertEqual('image/jpeg', output.mimetype)
        self.offline.assert_not_called()

    def test_revision_prevents_overwrite_even_after_reset(self):
        sample = places._jpeg(Image.new('RGB',places.SIZE,'#386941'))
        first = self.save(sample)
        self.save(sample, expected=409)
        self.clear('wrong', 409)
        second = self.save(sample, first['revision'])
        self.assertNotEqual(first, second)
        self.clear(first['revision'], 409)
        url = '/api/place/image?v='
        self.assertEqual(404, self.client.get(url+first['revision'], **self.options).status_code)
        cleared = self.clear(second['revision'])
        self.assertFalse(cleared['custom'])
        self.assertNotEqual('default', cleared['revision'])
        self.assertEqual(404, self.client.get(url+second['revision'], **self.options).status_code)
        self.assertEqual(404, self.client.get(url+cleared['revision'], **self.options).status_code)
        self.save(sample, expected=409)
        self.save(sample, cleared['revision'])

    def test_exif_removed_from_render_and_save(self):
        camera = Image.Exif()
        camera[270] = 'private-camera'
        camera[274] = 6
        source = io.BytesIO()
        Image.new('RGB', (300, 120), 'red').save(source, 'JPEG', exif=camera)
        with patch('places.landscape', return_value=Image.new('RGB',places.SIZE,'blue')) as paint:
            rendered = self.render(source.getvalue())
            photo = paint.call_args.args[0]
            self.assertEqual((120,300), photo.size)
            self.assertFalse(photo.info)
            self.assertNotIn(b'private-camera', rendered.data)
        returned = io.BytesIO()
        Image.new('RGB',places.SIZE,'white').save(returned, 'JPEG', exif=camera)
        self.assertIn(b'private-camera', returned.getvalue())
        saved = self.save(returned.getvalue())
        output = self.client.get('/api/place/image?v='+saved['revision'], **self.options)
        self.assertNotIn(b'private-camera', output.data)

    def test_session_and_origin(self):
        for method, name in [('post','/render'),('post',''),('delete','')]:
            url = '/api/place'+name
            public = getattr(self.app.test_client(), method)
            self.assertEqual(401, public(url, **self.options).status_code)
            self.assertEqual(403, getattr(self.client, method)(url, base_url=DEFAULT_ORIGIN).status_code)

    def test_bad_upload_and_overload(self):
        sample = places._jpeg(Image.new('RGB',(128,128),'white'))
        self.render(b'x'*(8*1024**2+1),413)
        self.render(b'broken',400)
        self.post('/render', {'photo':[(io.BytesIO(sample),'img') for _ in range(2)]},400)
        self.post('/render', {'photo':(io.BytesIO(sample),'img'),'mode':'external'},400)
        self.post('/render', {},400)
        with places._RENDER:
            self.render(sample,429)
        self.save(sample, expected=400)
        self.save(b'not a picture', expected=400)
        self.save(b'0'*(3*1024**2+1), expected=413)
        self.post('', {'revision':'default'},400)
        self.clear([],400)
        self.assertFalse(self.state()['place']['custom'])
        self.offline.assert_not_called()


if __name__ == '__main__':
    unittest.main()
