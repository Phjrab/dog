"""Fake HTTPS only. Never reads a real API key or a household album."""
import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
from werkzeug.exceptions import HTTPException

import portrait_api as api
from store import connect, get, init, put


SECRET = 'test-placeholder-not-an-actual-key'


def payload(color=(90, 40, 25, 0), size=1024):
    canvas = Image.new('RGBA', (size, size), color)
    ImageDraw.Draw(canvas).ellipse((124, 124, 900, 900), fill=(255, 246, 235, 255))
    buf = io.BytesIO()
    canvas.save(buf, 'PNG')
    return json.dumps({'data': [{'b64_json': base64.b64encode(buf.getvalue()).decode()}]}).encode()


class PortraitAPI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = init(tmp.name)
        self.photos = [Image.new('RGB', (64, 96), color) for color in ('red', 'blue')]
        for photo in self.photos:
            photo.info.update(exif=b'Exif\x00\x00test-user-private', icc_profile=b'test-user-private')
        http = patch.object(api.http.client, 'HTTPSConnection', autospec=True)
        self.https = http.start()
        self.addCleanup(http.stop)
        self.connection = self.https.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = payload()

    def command(self, name):
        with patch.object(api, 'init', return_value=self.path), patch.object(api, 'getpass', return_value=SECRET), \
                patch.object(api.os, 'umask'), patch('sys.argv', ['portrait_api.py', name]), \
                patch('sys.stdout', new_callable=io.StringIO) as log:
            api.main()
            self.assertNotIn(SECRET, log.getvalue())

    def status(self):
        with connect(self.path) as db:
            return api.status(db)

    def blocked(self, code=409):
        with self.assertRaises(HTTPException) as failure:
            api.generate(self.path, self.photos)
        self.assertEqual(failure.exception.code, code)
        self.assertNotIn(SECRET, str(failure.exception))
        return failure.exception

    def permit(self):
        self.command('key')
        self.command('allow')

    def test_isolated_from_meshy_and_permission_lifecycle(self):
        with connect(self.path, True) as db:
            put(db, avatar_until=2**35)
        self.assertEqual(self.status(), {'key': False, 'permitted': False})
        with self.assertRaises(SystemExit):
            self.command('allow')
        self.blocked()
        self.command('key')
        self.assertEqual(self.status(), {'key': True, 'permitted': False})
        self.blocked()
        with patch.object(api.time, 'time', return_value=1000):
            self.command('allow')
            self.assertTrue(self.status()['permitted'])
        with patch.object(api.time, 'time', return_value=1600):
            self.blocked()
        self.command('allow')
        self.command('lock')
        self.blocked()
        self.command('allow')
        self.command('key')
        self.blocked()
        self.command('allow')
        self.command('forget')
        self.blocked()
        self.assertFalse(self.status()['key'])
        with connect(self.path) as db:
            self.assertEqual(get(db, 'avatar_until'), str(2**35))
        self.https.assert_not_called()

    def test_insecure_key_or_symlink_refused(self):
        self.permit()
        location = self.path.with_name(api.KEY_FILE)
        self.assertEqual(location.stat().st_mode & 0o777, 0o600)
        location.chmod(0o644)
        self.blocked()
        location.chmod(0o600)
        private = location.rename(location.with_name('example.key'))
        location.symlink_to(private)
        self.blocked()
        self.assertFalse(self.status()['key'])
        self.https.assert_not_called()

    def test_bounds_and_single_and_six_images(self):
        self.permit()
        for photos, pose in (([], 0), (self.photos * 4, 0), (self.photos, 2),
                             (self.photos, -1), (self.photos, True),
                             ([Image.new('RGB', (64, 1201))], 0)):
            with self.assertRaises(HTTPException) as failure:
                api.generate(self.path, photos, pose)
            self.assertEqual(failure.exception.code, 400)
        self.assertTrue(self.status()['permitted'])
        self.https.assert_not_called()
        for total in (1, 6):
            self.command('allow')
            api.generate(self.path, (self.photos * 3)[:total])
            request = json.loads(self.connection.request.call_args.args[2])
            self.assertEqual(len(request['images']), total)

    def test_representative_first_no_metadata_transparent_result(self):
        self.permit()
        result = api.generate(self.path, self.photos, 1)
        self.assertEqual((result.mode, result.size), ('RGBA', (1024, 1024)))
        self.assertEqual(result.getchannel('A').getextrema(), (0, 255))
        self.https.assert_called_once_with('api.openai.com', timeout=180)
        self.connection.request.assert_called_once()
        method, endpoint, body, headers = self.connection.request.call_args.args
        self.assertEqual((method, endpoint), ('POST', '/v1/images/edits'))
        self.assertEqual(headers['Authorization'], 'Bearer ' + SECRET)
        self.assertNotIn(SECRET.encode(), body)
        params = json.loads(body)
        self.assertEqual(params['model'], api.MODEL)
        self.assertIs(params['store'], False)
        self.assertEqual(params['background'], 'transparent')
        self.assertEqual(params['n'], 1)
        self.assertEqual(len(params['images']), 2)
        for reference, channel in zip(params['images'], (2, 0)):
            prefix, data = reference['image_url'].split(',', 1)
            self.assertEqual(prefix, 'data:image/jpeg;base64')
            jpg = base64.b64decode(data, validate=True)
            self.assertNotIn(b'test-user-private', jpg)
            with Image.open(io.BytesIO(jpg)) as img:
                self.assertGreater(img.getpixel((5, 5))[channel], 240)
                self.assertFalse(img.getexif())
        self.blocked()
        self.https.assert_called_once()

    def test_redirect_timeout_and_malformed_images_spend_grant_once(self):
        self.command('key')
        for status, reply in ((307, b''), (403, SECRET.encode()), (200, b'{}'), (200, b'bad-json'),
                              (200, b'{"data":[{"b64_json":"bad"}]}'), (200, payload(size=400)),
                              (200, payload(color='white')), (200, b'x'*(api.RESPONSE_LIMIT+1))):
            self.command('allow')
            self.https.reset_mock()
            self.response.status = status
            self.response.read.return_value = reply
            self.blocked(502)
            self.blocked()
            self.https.assert_called_once()
            self.connection.close.assert_called_once()
        self.command('allow')
        self.https.reset_mock()
        self.connection.request.side_effect = TimeoutError(SECRET)
        failure = self.blocked(502)
        self.assertIsNone(failure.__context__)
        self.blocked()
        self.https.assert_called_once()

    def test_only_one_of_two_phones_spends_grant(self):
        self.permit()

        def call():
            try:
                api.generate(self.path, self.photos)
                return 200
            except HTTPException as exc:
                return exc.code

        with ThreadPoolExecutor(2) as pool:
            responses = [pool.submit(call) for _ in range(2)]
        self.assertEqual(sorted(task.result() for task in responses), [200, 409])
        self.https.assert_called_once()


if __name__ == '__main__':
    unittest.main()
