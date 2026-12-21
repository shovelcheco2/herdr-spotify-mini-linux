import io
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import local_player as local
import spotify_web as web


class LocalPlayerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = patch.object(local, 'ROOT', Path(folder.name))
        root.start()
        self.addCleanup(root.stop)

    @patch('local_player.platform.machine', return_value='x86_64')
    @patch('local_player.urlopen')
    def test_verified_install(self, urlopen, machine):
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode='w:gz') as bundle:
            member = tarfile.TarInfo('spotifyd')
            member.size = 4
            bundle.addfile(member, io.BytesIO(b'test'))
        data = archive.getvalue()
        urlopen.side_effect = [io.BytesIO(data), io.BytesIO(data)]
        with self.assertRaises(local.Problem):
            local.install()
        self.assertFalse(local.binary().exists())
        with patch.dict(local.ARCHIVES, x86_64=local.hashlib.sha256(data).hexdigest()):
            local.install()
            local.install()
        self.assertEqual(local.binary().read_bytes(), b'test')
        self.assertEqual(local.binary().stat().st_mode & 0o777, 0o700)
        self.assertEqual(urlopen.call_count, 2)

    @patch('local_player.subprocess.Popen')
    def test_normal_playback(self, popen):
        process = popen.return_value.__enter__.return_value
        process.stdout = iter([b'[INFO] connected', b'[INFO] playing'])
        local.receive()
        process.terminate.assert_not_called()
        self.assertFalse(local.failure().exists())

    @patch('local_player.running', return_value=False)
    def test_no_auto_authorization(self, running):
        with self.assertRaises(local.Problem):
            local.start()

    @patch('local_player.shutil.which', return_value='/usr/bin/systemd-run')
    @patch('local_player.subprocess.run')
    def test_login_is_separate(self, run, which):
        local.binary().touch()
        def login(args, **kwargs):
            self.assertEqual(args[1], 'authenticate')
            self.assertEqual(kwargs['umask'], 0o077)
            local.credentials().parent.mkdir()
            local.credentials().touch()
            return Mock(returncode=0)
        run.side_effect = login
        local.authorize()
        run.assert_called_once()
        self.assertTrue(local.credentials().is_file())

    @patch('local_player.running', return_value=False)
    @patch('local_player.subprocess.run')
    def test_start_private_service(self, run, running):
        local.binary().touch()
        local.credentials().parent.mkdir(parents=True)
        local.credentials().touch()
        run.return_value.returncode = 0
        local.start()
        args = run.call_args.args[0]
        self.assertEqual(args[:2], ['systemd-run', '--user'])
        self.assertIn('--receber', args)

    @patch('local_player.subprocess.Popen')
    def test_stop_at_first_audio_error(self, popen):
        process = popen.return_value.__enter__.return_value
        process.stdout = iter([b'[INFO] connected', b'[ERROR] error audio key 0 1', b'next'])
        local.receive()
        process.terminate.assert_called_once()
        self.assertEqual(next(process.stdout), b'next')
        self.assertTrue(local.failure().exists())
        with self.assertRaisesRegex(local.Problem, 'não liberou'):
            local.start()
        args = popen.call_args.args[0]
        for arg in ('--disable-discovery', '--no-audio-cache', '--use-mpris=false', '--no-daemon'):
            self.assertIn(arg, args)
        self.assertNotIn('authenticate', args)

    @patch('local_player.time.sleep')
    @patch('local_player.running', return_value=True)
    def test_wait_for_right_device(self, running, sleep):
        send = Mock(side_effect=[dict(devices=[dict(id='a', name='TV')]),
                                 dict(devices=[dict(id='b', name=local.NAME)]), {}])
        local.play(send)
        send.assert_called_with('/me/player', 'PUT', {'device_ids': ['b'], 'play': True})
        self.assertEqual(send.call_count, 3)

    @patch('local_player.time.sleep')
    @patch('local_player.running', return_value=True)
    def test_no_transfer_when_unavailable(self, running, sleep):
        send = Mock(return_value=dict(devices=[dict(id='a', name=local.NAME, is_restricted=True)]))
        with self.assertRaises(local.Problem):
            local.play(send)
        self.assertTrue(all(call.args == ('/me/player/devices',) for call in send.call_args_list))

    @patch('local_player.stop')
    def test_unlink_only_own_credentials(self, stop):
        local.credentials().parent.mkdir(parents=True)
        local.credentials().touch()
        local.binary().touch()
        local.forget()
        stop.assert_called_once()
        self.assertFalse(local.credentials().exists())
        self.assertTrue(local.binary().exists())

    @patch('spotify_web.Vault')
    @patch('local_player.authorize')
    @patch('local_player.play')
    def test_auth_does_not_transfer(self, play, authorize, vault):
        vault.return_value.read.return_value = {'client': 'test'}
        self.assertIn('message', web.run('local-auth'))
        authorize.assert_called_once()
        play.assert_not_called()
        self.assertIn('message', web.run('local'))
        play.assert_called_once()
