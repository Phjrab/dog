"""Diary illustration tests with a temporary household. No network or camera."""
from datetime import datetime
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import covers
from server import create_app, DEFAULT_ORIGIN
from store import connect, init, issue_pairing, get, put


class Backdrops(unittest.TestCase):
    def test_all_months_and_transitions_use_bundled_scenery(self):
        directory = Path(__file__).parent / 'static' / 'scenes'
        seasons = ['winter'] * 2 + ['spring'] * 3 + ['summer'] * 3 + ['autumn'] * 3 + ['winter']
        slots = ['night'] * 5 + ['morning'] * 5 + ['day'] * 7 + ['dusk'] * 3 + ['night'] * 4
        files = set()
        for m, season in enumerate(seasons, 1):
            for h, period in enumerate(slots):
                for minute in (0, 59):
                    self.assertEqual(covers.scenery(datetime(2028,m,1,h,minute)),
                                     dict(season=season, period=period))
                files.add(directory / f'{season}-{period}.webp')
        self.assertEqual(len(files),16)
        for path in files:
            with Image.open(path) as scene:
                self.assertGreater(scene.width, 1000)
                scene.verify()


class Illustration(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path=init(root.name)
        self.app=create_app(root.name,DEFAULT_ORIGIN)
        self.client=self.app.test_client()
        self.options=dict(base_url=DEFAULT_ORIGIN,headers={'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'})
        with connect(self.path,True) as db:
            pin=issue_pairing(db)
        self.assertEqual(self.client.post('/api/login',json={'code':pin},**self.options).status_code,200)
        http=patch('http.client.HTTPSConnection',side_effect=AssertionError('unexpected connection'))
        self.block=http.start()
        self.addCleanup(http.stop)

    def state(self):
        return self.client.get('/api/state',**self.options).json

    def render(self, photos, expected=200, **params):
        fields={'photos':[(io.BytesIO(image),'private.png') for image in photos],
                'method':'local','pose':'0'} | params
        response=self.client.post('/api/cover/render',data=fields,**self.options)
        response.request.input_stream.close()
        self.assertEqual(response.status_code,expected,response.json if response.is_json else '')
        return response

    def submit(self, art, revision='default', expected=200):
        data={'art':(io.BytesIO(art),'portrait.png'),'revision':revision}
        response=self.client.post('/api/cover',data=data,**self.options)
        response.request.input_stream.close()
        self.assertEqual(response.status_code,expected,response.json)
        return response.json.get('revision')

    def test_projection_privacy_and_concurrent_changes(self):
        poster=Path(__file__).parent.parent/'outputs'/'greeting-poster.png'
        result=self.render([poster.read_bytes(),poster.read_bytes()],pose='1')
        self.assertEqual(result.mimetype,'image/png')
        with Image.open(io.BytesIO(result.data)) as pic:
            self.assertEqual((pic.mode,pic.size),('RGBA',(900,900)))
            self.assertEqual(pic.getchannel('A').getextrema(),(0,255))
        self.assertEqual(self.state()['cover']['revision'],'default')
        token=self.submit(result.data)
        self.assertEqual(self.state()['memories'],[])
        self.assertEqual(self.state()['cover']['revision'],token)
        self.submit(result.data,expected=409)
        url='/api/cover/image?v='+token
        self.assertEqual(self.app.test_client().get(url,**self.options).status_code,401)
        response=self.client.get(url,**self.options)
        self.assertEqual(response.mimetype,'image/png')
        self.assertIn('no-store',response.headers['Cache-Control'])
        self.assertEqual(self.client.delete('/api/cover',json={'revision':'wrong'},**self.options).status_code,409)
        self.assertEqual(self.client.delete('/api/cover',json={'revision':token},**self.options).status_code,200)
        self.assertEqual(self.client.get(url,**self.options).status_code,404)
        self.assertEqual(self.state()['cover']['revision'],'default')

    def test_invalid_forms_and_unapproved_calls(self):
        src=covers.png(Image.new('RGB',(96,96),'white'))
        for method, url in [('post','cover/render'),('post','cover'),('delete','cover'),('get','cover/options')]:
            self.assertEqual(getattr(self.app.test_client(),method)('/api/'+url,**self.options).status_code,401)
            if method!='get':
                self.assertEqual(getattr(self.client,method)('/api/'+url,base_url=DEFAULT_ORIGIN).status_code,403)
        self.render([],400)
        self.render([src]*7,400)
        self.render([src],400,pose='1')
        self.render([src],400,method='other')
        self.render([src],400,method='openai')
        self.render([src],400,method='openai',consent='meshy-paid')
        self.render([src],400,consent='openai-portrait-paid')
        self.render([src],409,method='openai',consent='openai-portrait-paid')
        self.render([b'not-a-photo'],400)
        self.render([b'0'*(8*1024**2+1)],413)
        self.submit(src,expected=400)
        self.submit(covers.png(Image.new('RGBA',(900,900),'white')),expected=400)
        self.submit(covers.png(Image.new('RGBA',(900,900))),expected=400)
        self.block.assert_not_called()

    def test_send_only_explicit_choices_with_metadata_removed(self):
        photo=Image.new('RGB',(2000,1000),'brown')
        meta=Image.Exif()
        meta[270]='private camera label'
        buf=io.BytesIO()
        photo.save(buf,'JPEG',exif=meta)
        canvas=Image.new('RGBA',(1024,1024))
        ImageDraw.Draw(canvas).ellipse((150,80,800,790),fill='brown')
        with patch('portrait_api.generate',return_value=canvas) as engine:
            result=self.render([buf.getvalue()]*6,method='openai',pose='4',consent='openai-portrait-paid')
            path,images,pose=engine.call_args.args
            self.assertEqual((path,len(images),pose),(self.path,6,4))
            self.assertTrue(all(im.size==(1200,600) and not im.getexif() and not im.info for im in images))
        self.assertNotIn(b'private',result.data)
        self.submit(result.data)

    def test_partial_results_and_recovery(self):
        src=covers.png(Image.new('RGB',(96,96),'gray'))
        with patch('cutout.mask',side_effect=covers.cutout.Unavailable('offline')):
            self.render([src],503)
        matte=Image.new('L',(96,96))
        ImageDraw.Draw(matte).ellipse((20,8,75,90),fill=255)
        with patch('cutout.mask',side_effect=[matte,Image.new('L',(96,96))]):
            response=self.render([src,src])
            self.assertEqual(response.headers.get('X-Skipped-Photos'),'2')
        with patch('cutout.mask',return_value=Image.new('L',(96,96))):
            self.render([src],400)
        self.assertEqual(self.state()['cover']['revision'],'default')

    def test_link_revocation_and_logout_lock_external_service(self):
        for command in ('revoke-others','logout'):
            with connect(self.path,True) as db:
                put(db,portrait_until=2**34)
            self.client.post('/api/'+command,json={},**self.options)
            with connect(self.path) as db:
                self.assertEqual(get(db,'portrait_until'),'0')
