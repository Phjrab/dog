"""No downloaded model, network, application database or inference server."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import vision_trial as trial


class Trial(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.photo = self.root/'private-image.jpg'
        exif = Image.Exif()
        exif[270]='private caption'
        Image.new('RGB',(1600,800)).save(self.photo,exif=exif)
        self.mock(patch.dict(os.environ,MOMO_VISION_HOME=folder.name,MOMO_MODELS=folder.name,
                             HTTPS_PROXY='http://example.invalid',LLAMA_ARG_HOST='invalid'))
        for name in ('socket.socket','socket.getaddrinfo','sqlite3.connect','store.init',
                     'urllib.request.urlopen'):
            self.mock(patch(name,side_effect=AssertionError(name)))
        self.transport = self.mock(patch.object(trial.local_ai,'PrivateHTTP'))

    def mock(self,context):
        self.addCleanup(context.stop)
        return context.start()

    def test_no_database_file_and_one_clean_image(self):
        answer = '작은 강아지가 풀밭에 앉아 있어요.'
        conn = self.transport.return_value
        res = conn.getresponse.return_value
        res.status = 200
        res.read.return_value = json.dumps({'choices':[{'message':{'content':answer}}]}).encode()
        with patch.object(trial.local_ai,'enabled',return_value=True):
            self.assertEqual(trial.describe(self.photo),answer)
        self.transport.assert_called_once_with(self.root.resolve()/'momo-vision.sock')
        method,route,body,_ = conn.request.call_args.args
        self.assertEqual((method,route),('POST','/v1/chat/completions'))
        self.assertNotIn(self.photo.name.encode(),body)
        request = json.loads(body)
        self.assertEqual(len(request['messages']),1)
        parts = request['messages'][0]['content']
        self.assertEqual([x['type'] for x in parts],['image_url','text'])
        kind,encoded = parts[0]['image_url']['url'].split(',',1)
        self.assertEqual(kind,'data:image/jpeg;base64')
        raw = base64.b64decode(encoded,validate=True)
        self.assertNotIn(b'private caption',raw)
        with Image.open(io.BytesIO(raw)) as pic:
            self.assertEqual(pic.size,(768,384))
            self.assertFalse(pic.getexif())
        self.assertEqual(list(self.root.iterdir()),[self.photo])
        conn.close.assert_called_once()

    def test_socket_missing_or_public_folder(self):
        with self.assertRaises(ValueError):
            trial.describe(self.photo)
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            trial.address()
        self.transport.assert_not_called()

    def test_file_constraints(self):
        link = self.root/'link'
        link.symlink_to(self.photo)
        bad = self.root/'bad'
        bad.write_bytes(b'bad')
        for path in (link,bad,self.root,'https://example.invalid/photo.jpg'):
            with self.assertRaises((ValueError,OSError)):
                trial.image_data(path)
        with patch.object(trial,'LIMIT',10), self.assertRaises(ValueError):
            trial.image_data(self.photo)

    def test_bad_output_is_not_displayed(self):
        conn = self.transport.return_value
        res = conn.getresponse.return_value
        with patch.object(trial.local_ai,'enabled',return_value=True):
            for status,text in [(503,'오류'),(200,'english'),(200,'가'*151),(200,'강아지\x1b[31m')]:
                res.status = status
                res.read.return_value = json.dumps({'choices':[{'message':{'content':text}}]}).encode()
                with self.assertRaises(ValueError):
                    trial.describe(self.photo)
        self.assertEqual(conn.close.call_count,4)

    def test_pinned_weight_pair(self):
        fake = {'a.gguf':hashlib.sha256(b'a').hexdigest(),'b.gguf':hashlib.sha256(b'b').hexdigest()}
        with patch.object(trial,'WEIGHTS',fake):
            for name in fake:
                (self.root/name).write_bytes(name[0].encode())
            self.assertEqual(len(trial.files()),2)
            (self.root/'b.gguf').write_bytes(b'other')
            with self.assertRaises(ValueError):
                trial.files()

    def test_offline_server_launch_is_mocked(self):
        with patch.object(trial,'files',return_value=['model.gguf','projection.gguf']), \
             patch('shutil.which',return_value='/mock/llama-server'),patch('os.execve') as run, \
             patch('builtins.print'):
            trial.serve(True)
        exe,args,env = run.call_args.args
        self.assertEqual(exe,'/mock/llama-server')
        self.assertEqual(args[args.index('--mmproj')+1],'projection.gguf')
        self.assertEqual(args[args.index('--host')+1],str(self.root.resolve()/'momo-vision.sock'))
        for flag in ('--offline','--no-webui','--log-disable','--no-mmproj-offload','--no-cache-prompt'):
            self.assertIn(flag,args)
        self.assertNotIn('LLAMA_ARG_HOST',env)
        self.assertNotIn('HTTPS_PROXY',env)


if __name__=='__main__':
    unittest.main()
