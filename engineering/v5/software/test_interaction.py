"""No network, GPU, camera, microphone or speaker required."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import array

import local_ai
from server import create_app,DEFAULT_ORIGIN
from store import init,connect,issue_pairing
from voice import speak,record


class Interaction(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name).resolve()
        self.path=init(self.home)
        self.app=create_app(self.home,DEFAULT_ORIGIN)
        self.browser=self.app.test_client()
        self.opts={'base_url':DEFAULT_ORIGIN,'headers':{'Origin':DEFAULT_ORIGIN,'X-Maltese-UI':'1'}}
        self.sign(self.browser)

    def sign(self,browser):
        with connect(self.path,True) as db:
            code=issue_pairing(db)
        self.assertEqual(browser.post('/api/login',json={'code':code},**self.opts).status_code,200)

    def talk(self,text,**extra):
        response=self.browser.post('/api/talk',json={'text':text,**extra},**self.opts)
        self.assertEqual(response.status_code,200)
        return response.json

    def add(self):
        data={'day':'2025-04-12','title':'제주 첫날','note':'솜이가 처음으로 눈밭을 뛰었어.'}
        resp=self.browser.post('/api/memories',data=data,**self.opts)
        self.assertEqual(resp.status_code,201)
        return resp.json['id']

    def test_local_match_and_followup(self):
        memory=self.add()
        r=self.talk('제주도에서 뭘 했더라?')
        self.assertEqual(r['id'],memory)
        self.assertIn('눈밭',r['reply'])
        self.assertEqual(r['engine'],'basic')
        self.assertIn('4월 12일',self.talk('그날은 언제였지?',recent=memory)['reply'])
        self.assertEqual(self.talk('부산에서 뭐 했지?',recent=memory)['id'],0)
        self.assertEqual(self.talk('제주 첫날',remember=False,pin=memory)['id'],0)

    def test_explicit_pin_edit_and_delete(self):
        n=self.add()
        self.assertEqual(self.talk('다시 보여 줘',pin=n)['id'],n)
        data={'day':'2025-01-13','title':'서울 첫날','note':'봄비를 맞았어.'}
        self.browser.post(f'/api/memories/{n}/edit',json=data,**self.opts)
        self.assertIn('봄비',self.talk('서울 첫날 기억나?')['reply'])
        self.assertEqual(self.talk('제주 첫날 기억나?')['id'],0)
        self.browser.delete(f'/api/memories/{n}',**self.opts)
        self.assertEqual(self.talk('다시 보여 줘',pin=n)['engine'],'search')

    def test_prompt_is_not_saved(self):
        phrase='오늘은 조금 지쳤는데 말해줄래'
        self.talk(phrase)
        for p in self.home.glob('home.sqlite3*'):
            self.assertNotIn(phrase.encode('utf-8'),p.read_bytes())

    def test_model_with_only_approved_text(self):
        n=self.add()
        with patch('local_ai.PrivateHTTP') as client,patch('local_ai.enabled',return_value=True):
            r=client.return_value.getresponse.return_value
            r.status=200
            r.read.return_value=b'{"choices":[{"message":{"content":"happy"}}]}'
            self.assertEqual(self.talk('제주에서 뭐 했지?')['engine'],'qwen')
            client.assert_called_once_with(self.home/'momo-llm.sock')
            payload=json.loads(client.return_value.request.call_args.args[2])
            user=json.loads(payload['messages'][-1]['content'])
            self.assertEqual(set(user['memory']),{'title','note','day'})
            self.assertNotIn('tools',payload)
            r.read.return_value=b'{"choices":[{"message":{"content":"run motors"}}]}'
            self.assertEqual(self.talk('안녕',pin=n)['engine'],'basic')

    def test_record_changed_while_model_busy(self):
        n=self.add()
        def erase(*_):
            self.browser.delete(f'/api/memories/{n}',**self.opts)
            return 'stale'
        with patch('local_ai.infer',side_effect=erase):
            c=self.app.test_client()
            self.sign(c)
            self.assertEqual(c.post('/api/talk',json={'text':'이야기','pin':n},**self.opts).status_code,409)

    def test_voice_rejects_silence_and_discards_audio(self):
        with patch('local_ai.subprocess.run') as run:
            self.assertEqual(local_ai.transcribe(('fake','unused'),bytes(32000),self.home),'')
            run.assert_not_called()
            sample=array.array('h',[3000,-3000]*8000).tobytes()
            run.return_value.stdout='테스트 문장'.encode('utf8')
            self.assertEqual(local_ai.transcribe(('fake','unused'),sample,self.home),'테스트 문장')
            wav=Path(run.call_args.args[0][4])
            self.assertFalse(wav.exists())

    def test_alsa_and_speech_use_local_arguments(self):
        with patch('voice.subprocess.run') as run:
            record('default',5)
            args=run.call_args.args[0]
            self.assertIn('16000',args)
            speak('솜이야 안녕')
            self.assertNotIn('솜이야 안녕',run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs['input'],'솜이야 안녕'.encode())

    def test_session_boundaries(self):
        other=self.app.test_client()
        for key in ['avatar','senses','companion','avatar/model']:
            self.assertEqual(other.get('/api/'+key,**self.opts).status_code,401)
        for key in ['talk','face','touch','transcribe','avatar/create','revoke-others']:
            self.assertEqual(other.post('/api/'+key,json={},**self.opts).status_code,401)
        self.sign(other)
        self.assertEqual(self.browser.post('/api/revoke-others',json={},**self.opts).status_code,200)
        self.assertEqual(other.get('/api/state',**self.opts).status_code,401)
        self.assertEqual(self.browser.get('/api/state',**self.opts).status_code,200)

    def test_validation(self):
        for url,body in [('talk',{'text':'x','pin':True}),('talk',{'text':'a'*301}),
                         ('talk',{'text':'x','history':[['fake']]}),('talk',{'text':'x','command':'pet'}),
                         ('face',{'x':1.1,'y':.4}),('touch',{'power':True})]:
            self.assertEqual(self.browser.post('/api/'+url,json=body,**self.opts).status_code,400)
        self.assertFalse(local_ai.grounded('어제 같이 공원에서 뛰었어','안녕'))
        self.assertFalse(local_ai.grounded('오늘은 힘들었ne','오늘 피곤해'))


if __name__=='__main__':
    unittest.main()
