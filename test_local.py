import json
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import local_player as local
import spotify_web as web


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.vault = Mock()
        self.session = dict(client='a' * 32, access='access', refresh='refresh', expires=time.time() + 3600,
                            local='test-session')
        self.vault.read.return_value = self.session
        self.server = local.PlaybackServer(self.vault, self.session['local'])
        self.initial = self.key = self.server.key
        self.url = 'http://' + self.server.host
        thread = threading.Thread(target=self.server.serve_forever, args=(.01,), daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.key = self.post('/start')['key']

    def post(self, path, **headers):
        fields = {'Authorization': 'Bearer ' + self.key, 'Origin': self.url, **headers}
        with urlopen(Request(self.url + path, headers=fields, method='POST'), timeout=3) as response:
            return json.load(response)

    def test_only_session_can_read_token(self):
        with urlopen(self.url, timeout=3) as response:
            page = response.read()
            self.assertNotIn(self.key.encode(), page)
            self.assertNotIn(b'__NONCE__', page)
            self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
        for fields in [dict(Authorization='Bearer ' + self.initial), dict(Authorization='Bearer invalid'), dict(Origin='null'), dict(Host='other.example')]:
            with self.assertRaises(HTTPError) as error:
                self.post('/token', **fields)
            self.assertEqual(error.exception.code, 403)
            error.exception.close()
        self.vault.read.assert_not_called()
        self.assertEqual(self.post('/token'), {'access': 'access'})

    @patch('local_player.exchange')
    def test_renew(self, exchange):
        self.session['expires'] = 0
        exchange.return_value = dict(access='new', refresh='next', expires=time.time() + 3600)
        self.assertEqual(self.post('/token'), {'access': 'new'})
        self.assertEqual(self.post('/token'), {'access': 'new'})
        exchange.assert_called_once()
        self.assertEqual(self.vault.write.call_args.args[0]['local'], 'test-session')

    @patch('local_player.api')
    def test_transfer_by_explicit_action(self, api):
        self.post('/ping')
        self.post('/token')
        with self.assertRaises(HTTPError) as error:
            self.post('/transfer', **{'X-Device': 'bad/id'})
        error.exception.close()
        api.assert_not_called()
        self.post('/transfer', **{'X-Device': 'id-pc'})
        api.assert_called_once_with(self.vault, self.session, '/me/player', 'PUT',
                                    {'device_ids': ['id-pc'], 'play': True})
        self.post('/end')
        self.assertEqual(self.server.deadline, 0)

    def test_logout_revokes_access(self):
        self.vault.read.return_value = None
        with self.assertRaises(HTTPError) as error:
            self.post('/token')
        self.assertEqual(error.exception.code, 401)
        error.exception.close()
        self.assertEqual(self.server.deadline, 0)


class AuthorizationTests(unittest.TestCase):
    @patch('local_player.launch', return_value='Aberto')
    @patch('spotify_web.authorize')
    @patch('spotify_web.Vault')
    def test_only_local_playback_needs_streaming(self, vault, authorize, launch):
        client = 'a' * 32
        vault.return_value.read.return_value = dict(client=client)
        web.run('account')
        authorize.assert_not_called()
        authorize.return_value = dict(client=client, access='test')
        self.assertEqual(web.run('local')['message'], 'Aberto')
        authorize.assert_called_once_with(client, web.SCOPES + ' ' + web.LOCAL_SCOPES)
        self.assertNotIn('streaming', web.SCOPES)
        vault.return_value.read.return_value = vault.return_value.write.call_args.args[0]
        web.run('local')
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(authorize.call_count, 1)

    @patch('local_player.launch')
    @patch('spotify_web.authorize', side_effect=web.Problem('Cancelado'))
    @patch('spotify_web.Vault')
    def test_cancel_preserves_remote_session(self, vault, authorize, launch):
        vault.return_value.read.return_value = dict(client='a' * 32)
        self.assertEqual(web.run('local'), dict(connected=True, error='Cancelado'))
        vault.return_value.write.assert_not_called()
        launch.assert_not_called()
