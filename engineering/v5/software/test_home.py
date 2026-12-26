"""Offline tests. Creates only temporary databases, photos and a mock MP4 payload."""
import io
import tempfile
import time
import unittest
from pathlib import Path

from PIL import Image
from presence import Detector
from server import create_app, DEFAULT_ORIGIN, status
from store import connect, init, issue_pairing, presence, put, get


class DashboardTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = init(folder.name)
        self.assets = Path(folder.name)
        self.app = create_app(folder.name, DEFAULT_ORIGIN, self.assets)
        self.client = self.app.test_client()
        self.opts = dict(base_url=DEFAULT_ORIGIN,
                         headers={'Origin':DEFAULT_ORIGIN, 'X-Maltese-UI':'1'})
        with connect(self.path,True) as db:
            self.code = issue_pairing(db)

    def post(self, url, body, expected=200):
        response = self.client.post('/api/'+url,json=body,**self.opts)
        self.assertEqual(response.status_code, expected)
        return response.json

    def login(self):
        return self.post('login', {'code':self.code})

    def state(self):
        return self.client.get('/api/state', **self.opts).json

    def add(self, title='제주 첫날', note='바닷가 모래를 밟자', photo=None, expected=201):
        form = {'title':title, 'note':note, 'day':'2025-08-02'}
        if photo is not None:
            form['photo'] = (io.BytesIO(photo), '../../pet.png')
        response = self.client.post('/api/memories', data=form, **self.opts)
        response.request.input_stream.close()
        self.assertEqual(response.status_code, expected)
        return response.json

    def test_server_state(self):
        model=self.assets/"model"
        model.write_text("NVIDIA Jetson Orin Nano")
        zone=self.assets/"thermal_zone7"
        zone.mkdir()
        (zone/"type").write_text("cpu-thermal")
        (zone/"temp").write_text("55400")
        self.assertEqual(status(self.assets,model,self.assets)["temperature"],55.4)
        model.write_text("Mac")
        self.assertIsNone(status(self.assets,model,self.assets)["temperature"])

    def test_pair_once_logout_and_origin(self):
        self.assertEqual(self.client.get('/api/state', **self.opts).status_code,401)
        self.assertEqual(self.client.get('/api/state',base_url='http://wrong-domain:8765').status_code,403)
        self.assertEqual(self.client.post('/api/login',base_url=DEFAULT_ORIGIN,
                                          json={'code':self.code}).status_code,403)
        self.login()
        self.post('login', {'code':self.code},401)
        self.assertEqual(self.state()['devices'],1)
        self.post('logout',{})
        self.assertEqual(self.client.get('/api/state', **self.opts).status_code,401)

    def test_pair_timeout_and_attempts(self):
        for _ in range(5):
            self.post('login', {'code':'bad'},401)
        self.post('login', {'code':self.code},401)
        with connect(self.path,True) as db:
            code=issue_pairing(db)
            put(db,pair_until=int(time.time())-5)
        self.post('login',{'code':code},401)

    def test_image_roundtrip_and_delete(self):
        self.login()
        buf=io.BytesIO()
        photo=Image.new('RGB',(2400,1200),color='white')
        exif=Image.Exif()
        exif[270]='private-caption'
        photo.save(buf,format='JPEG',exif=exif)
        number=self.add(photo=buf.getvalue())['id']
        url=f'/api/memories/{number}'
        picture=self.client.get(url+'/photo',**self.opts)
        self.assertEqual(picture.content_type,'image/jpeg')
        self.assertEqual(Image.open(io.BytesIO(picture.data)).size,(1920,960))
        self.assertNotIn(b'private-caption',picture.data)
        thumb=self.client.get(url+'/photo?size=small',**self.opts)
        self.assertEqual(Image.open(io.BytesIO(thumb.data)).size,(420,210))
        other=self.app.test_client()
        self.assertEqual(other.get(url+'/photo',**self.opts).status_code,401)
        reply=self.post('recall',{'query':'제주에서 뭐 했어?'})
        self.assertIn('모래',reply['reply'])
        self.assertEqual(reply['id'],number)
        self.assertEqual(self.client.delete(url, **self.opts).status_code,200)
        self.assertEqual(self.state()['memories'],[])
        self.assertEqual(self.state()['message'],'')
        self.assertEqual(self.client.get(url+'/photo',**self.opts).status_code,404)

    def test_photo_validation(self):
        self.login()
        self.add(photo=b'<svg></svg>',expected=400)
        self.add(note='',expected=400)
        self.add(title='A'*57,expected=400)
        self.add(photo=b'A'*(9*1024*1024),expected=413)

    def test_recall_and_automated_presence(self):
        self.login()
        first=self.add()['id']
        self.add('강릉 여행','작은 게를 만난 날')
        self.assertEqual(self.post('recall',{'query':'제주 바다'})['id'],first)
        self.assertEqual(self.post('recall',{'query':'크리스마스'})['id'],0)
        token=self.post('phone-token',{})['token']
        phone=self.app.test_client()
        auth={'Authorization':'Bearer '+token}
        def webhook(action):
            return phone.post('/api/phone/'+action,base_url=DEFAULT_ORIGIN,headers=auth)
        self.assertEqual(phone.post('/api/phone/home',base_url=DEFAULT_ORIGIN).status_code,403)
        self.assertEqual(phone.get('/api/state',base_url=DEFAULT_ORIGIN,headers=auth).status_code,401)
        self.assertEqual(webhook('home').status_code,204)
        state=self.state()
        self.assertEqual((state['source'],state['presence']),('phone','home'))
        self.assertNotIn(token,str(state))
        self.assertIn('강릉',state['message'])
        self.assertEqual(webhook('home').status_code,204)
        self.assertEqual(self.state()['message'],state['message'])
        self.assertEqual(webhook('away').status_code,204)
        self.assertEqual(self.state()['presence'],'away')
        self.client.delete('/api/phone-token',**self.opts)
        self.assertEqual(webhook('home').status_code,403)

    def test_video_range(self):
        self.login()
        self.assertFalse(self.state()['video'])
        (self.assets/'greeting.mp4').write_bytes(b'MOVIE')
        self.assertTrue(self.state()['video'])
        with self.client.get('/api/video',base_url=DEFAULT_ORIGIN,headers={'Range':'bytes=0-1'}) as r:
            self.assertEqual((r.status_code,r.data),(206,b'MO'))

    def test_pair_cookie_tls(self):
        origin='https://192.168.99.4:8765'
        app=create_app(self.assets,origin,self.assets)
        client=app.test_client()
        response=client.post('/api/login',base_url=origin,json={'code':self.code},
                             headers={'Origin':origin,'X-Maltese-UI':'1'})
        for key in ('__Host-maltese=','HttpOnly','Secure','SameSite=Strict'):
            self.assertIn(key,response.headers['Set-Cookie'])
        self.assertEqual(client.get('/api/state',base_url=origin).status_code,200)

    def test_db_restart(self):
        self.login()
        self.post('name',{'name':'별이'})
        self.add()
        fresh=create_app(self.assets,DEFAULT_ORIGIN,self.assets).test_client()
        new=self.post('pair',{})['code']
        fresh.post('/api/login',json={'code':new},**self.opts)
        state=fresh.get('/api/state',**self.opts).json
        self.assertEqual(state['devices'],2)
        self.assertEqual(state['name'],'별이')
        self.assertEqual(state['memories'][0]['title'],'제주 첫날')

    def test_ble_threshold_and_source(self):
        d=Detector()
        for t,r in [(0,-88),(1,-63),(2,-55),(2.1,-50)]:
            self.assertIsNone(d.sample(t,r))
        self.assertEqual(d.sample(3,-62),'home')
        self.assertIsNone(d.sample(4,-60))
        self.assertIsNone(d.sample(123))
        self.assertEqual(d.sample(124),'away')
        self.assertIsNone(d.sample(130))
        with connect(self.path, True) as db:
            self.assertTrue(presence(db,'home','phone'))
            self.assertFalse(presence(db,'away','ble'))
            self.assertEqual(get(db,'presence'),'home')


if __name__ == '__main__':
    unittest.main()
