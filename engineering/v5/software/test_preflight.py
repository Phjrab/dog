"""Read-only diagnostics with isolated test data. No peripheral is opened."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import models
import preflight as pre


class Diagnostics(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.secret = 'SECRET_DO_NOT_PRINT_6173'
        self.home = self.root/self.secret
        self.base = self.root/'weights'
        self.dev = self.root/'dev'
        self.dev.mkdir()
        settings = dict(MALTESE_HOME=str(self.home), MOMO_MODELS=str(self.base),
                        MOMO_FFMPEG=str(self.home), MOMO_LLAMA=str(self.home),
                        MOMO_WHISPER=str(self.home), MOMO_PRIVATE_TOKEN=self.secret)
        env = patch.dict(os.environ,settings)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('MOMO_WHISPER_MODEL',None)
        files = patch.multiple(pre, DEV=self.dev, L4T=self.root/'release',
                               DPKG=self.root/'dpkg',MEMINFO=self.root/'memory')
        files.start()
        self.addCleanup(files.stop)

    def report(self, **kwargs):
        rows = pre.diagnose(**kwargs)
        self.assertNotIn(self.secret,json.dumps(rows,ensure_ascii=False))
        return {r['name']:r['status'] for r in rows}

    def test_no_writes_no_opening_db_or_peripherals(self):
        def forbid(*args, **kwargs):
            self.fail('unexpected process, connection, model load or DB read')
        with contextlib.ExitStack() as stack:
            for method in ('sqlite3.connect','socket.socket','subprocess.run','subprocess.Popen',
                           'urllib.request.urlopen','store.init','models.valid'):
                stack.enter_context(patch(method,forbid))
            rows = self.report(camera='rtsp://'+self.secret)
        self.assertEqual(rows['DB 폴더'],pre.OK)
        self.assertEqual(rows['카메라 경로'],pre.WARN)
        self.assertFalse(self.home.exists())
        self.assertFalse(self.base.exists())

    def test_private_directory_and_files(self):
        self.home.mkdir(mode=0o700)
        db = self.home/'home.sqlite3'
        db.write_text(self.secret)
        db.chmod(0o600)
        self.assertEqual(self.report()['DB 파일'],pre.OK)
        wal = self.home/'home.sqlite3-wal'
        wal.write_text('sample')
        wal.chmod(0o644)
        self.assertEqual(self.report()['DB 파일'],pre.FAIL)
        self.home.chmod(0o755)
        self.assertEqual(self.report()['DB 폴더'],pre.FAIL)
        self.assertEqual(db.read_text(),self.secret)

    def test_link_rejected_and_no_socket_created(self):
        self.home.mkdir(mode=0o700)
        (self.home/'home.sqlite3').symlink_to(self.root/'missing')
        self.assertEqual(self.report()['DB 파일'],pre.FAIL)
        sock = self.home/'momo-llm.sock'
        self.assertFalse(sock.exists())
        sock.symlink_to(self.root/'missing')
        self.assertEqual(self.report()['로컬 소켓'],pre.FAIL)

    def test_model_checks_are_explicit_and_local(self):
        self.base.mkdir()
        model = self.base/'sample.bin'
        model.write_bytes(b'not a model')
        good = hashlib.sha256(model.read_bytes()).hexdigest()
        fake = dict(chat=('', '', 'sample.bin', good), speech=('', '', 'sample.bin', good))
        with patch.object(models,'FILES',fake):
            with patch.object(models,'valid',side_effect=AssertionError('unexpected model read')):
                self.assertEqual(self.report()['Qwen3'],pre.OK)
            self.assertEqual(self.report(verify=True)['Whisper'],pre.OK)
            model.write_bytes(b'corrupt')
            self.assertEqual(self.report(verify=True)['Qwen3'],pre.FAIL)
            with patch.dict(os.environ,MOMO_WHISPER_MODEL=str(self.home)):
                self.assertEqual(self.report(verify=True)['Whisper'],pre.WARN)

    def test_jetpack_and_ram_do_not_print_raw_system_metadata(self):
        pre.L4T.write_text('# R36 (release), REVISION: 4.3, DEVICE: '+self.secret)
        pre.DPKG.write_text('Package: nvidia-jetpack\nStatus: install ok installed\nVersion: 6.2+b77\n')
        pre.MEMINFO.write_text('MemTotal: 8388608 kB\nMemAvailable: 1048576 kB\n')
        self.assertEqual(pre.installed_versions(),('R36.4.3','6.2'))
        self.assertEqual(pre.memory(), (8*pre.GIB,pre.GIB))
        rows = self.report()
        self.assertEqual(rows['메모리'], pre.WARN)
        self.assertEqual(rows['JetPack'], pre.OK)
        pre.DPKG.write_text('Package: nvidia-jetpack\nStatus: deinstall ok config-files\nVersion: 6.2\n')
        self.assertEqual(pre.installed_versions(),('R36.4.3',''))

    def test_module_discovery_does_not_import_gpio(self):
        pkg = self.root/'PretendBoard'
        pkg.mkdir()
        (pkg/'__init__.py').write_text('raise AssertionError()')
        (pkg/'GPIO.py').write_text('raise AssertionError()')
        with patch.object(sys,'path',[str(self.root)]):
            self.assertIsNotNone(pre.module('PretendBoard.GPIO'))
        self.assertNotIn('PretendBoard',sys.modules)

    def test_file_not_camera(self):
        node = self.dev/'video0'
        node.write_bytes(b'not UVC')
        self.assertEqual(self.report(camera=str(node))['카메라 경로'],pre.WARN)
        self.assertEqual(self.report()['카메라 경로'],pre.WARN)

    def test_invalid_cli_argument_does_not_echo_input(self):
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream), patch.object(sys,'argv',['preflight.py',self.secret]):
            with self.assertRaises(SystemExit) as state:
                pre.main()
        self.assertEqual(state.exception.code,2)
        self.assertNotIn(self.secret,stream.getvalue())

    def test_cli_redaction_and_codes(self):
        for strict in (False, True):
            stream = io.StringIO()
            argv = ['preflight.py','--json','--camera',str(self.home)] + (['--strict'] if strict else [])
            with contextlib.redirect_stdout(stream), patch.object(sys,'argv',argv):
                exit_code = pre.main()
            self.assertNotIn(self.secret,stream.getvalue())
            rows = json.loads(stream.getvalue())
            self.assertEqual(exit_code,pre.result(rows,strict))
            if strict:
                self.assertEqual(exit_code,1)
        self.assertEqual(pre.result([dict(status=pre.WARN)],False),0)
        self.assertEqual(pre.result([dict(status=pre.FAIL)],False),1)


if __name__ == '__main__':
    unittest.main()
