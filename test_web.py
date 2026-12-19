import base64
import hashlib
import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen

import player
import spotify_web as web


class QueueTests(unittest.TestCase):
    def setUp(self):
        store = patch('spotify_web.Vault')
        self.vault = store.start().return_value
        self.addCleanup(store.stop)
        self.vault.read.return_value = dict(client='a' * 32, access='test', refresh='old', expires=10**10)
        network = patch('spotify_web.fetch')
        self.fetch = network.start()
        self.addCleanup(network.stop)
        self.uri = 'spotify:track:' + 'B' * 22

    def test_offline(self):
        self.vault.read.return_value = None
        self.assertEqual(player.run('web:queue'), {'connected': False})
        self.fetch.assert_not_called()
        self.assertEqual(web.run('disconnect'), {'connected': False})
        self.vault.clear.assert_called_once()

    def test_items(self):
        self.fetch.return_value = {'queue': [
            dict(uri=self.uri, name='Farol', artists=[{'name': 'A'}, {'name': 'B'}], duration_ms=179999),
            dict(uri=self.uri, is_playable=False), dict(uri='spotify:episode:' + 'C' * 22), None]}
        songs = web.run('queue')['items']
        self.assertEqual(songs[0], dict(uri=self.uri, title='Farol', artist='A, B', seconds=179))
        self.assertEqual([s['uri'] for s in songs[1:]], ['', ''])
        self.assertEqual(self.fetch.call_args.args[0].full_url, web.PLAYER + '/queue')

    def test_selection(self):
        self.assertIn('error', web.run('select:spotify:track:bad'))
        self.fetch.assert_not_called()
        self.assertTrue(web.run('select:' + self.uri)['played'])
        request = self.fetch.call_args.args[0]
        self.assertEqual((request.method, request.full_url), ('PUT', web.PLAYER + '/play'))
        self.assertEqual(json.loads(request.data), {'uris': [self.uri]})

    def test_renew(self):
        self.fetch.side_effect = [HTTPError('', 401, '', {}, None),
                                  dict(access_token='new', expires_in=3600), {'queue': []}]
        self.assertEqual(web.run('queue')['items'], [])
        self.assertEqual(self.vault.write.call_args.args[0]['refresh'], 'old')
        self.assertEqual(self.fetch.call_args.args[0].headers['Authorization'], 'Bearer new')

    def test_expired(self):
        self.vault.read.return_value['expires'] = 0
        self.fetch.side_effect = [dict(access_token='new', refresh_token='next', expires_in=3600), {}]
        self.assertEqual(web.run('queue')['items'], [])
        self.assertEqual(self.vault.write.call_args.args[0]['refresh'], 'next')

    def test_errors(self):
        for status in (403, 404, 429, 500):
            self.fetch.side_effect = HTTPError('', status, 'private', {}, None)
            result = web.run('queue')
            self.assertTrue(result['connected'])
            self.assertNotIn('private', result['error'])
        self.assertIn('error', web.run('connect:invalid'))

    def test_callback(self):
        server = web.Loopback(('127.0.0.1', 0), web.Callback)
        callback = 'http://127.0.0.1:%d/callback' % server.server_port
        received = []
        def browser(url, context):
            query = parse_qs(urlsplit(url).query)
            received.append(query)
            def redirect():
                try:
                    urlopen(callback + '?state=wrong&code=wrong', timeout=3)
                except HTTPError as error:
                    received.append(error.code)
                    error.close()
                with urlopen(callback + '?state=' + query['state'][0] + '&code=ok', timeout=3) as response:
                    response.read()
            threading.Thread(target=redirect, daemon=True).start()
        self.fetch.side_effect = [dict(access_token='test', refresh_token='renew', expires_in=3600), {}]
        with patch.object(web, 'CALLBACK', callback), patch.object(web, 'Loopback', return_value=server), \
                patch.object(web.Gio.AppInfo, 'launch_default_for_uri', browser):
            result = web.run('connect:' + 'a' * 32)
        self.assertTrue(result['connected'])
        query, status = received
        self.assertEqual(status, 400)
        fields = parse_qs(self.fetch.call_args_list[0].args[0].data.decode())
        self.assertEqual(fields['code'], ['ok'])
        self.assertNotIn('client_secret', fields)
        digest = hashlib.sha256(fields['code_verifier'][0].encode()).digest()
        self.assertEqual(query['code_challenge'], [base64.urlsafe_b64encode(digest).decode().rstrip('=')])
        self.assertEqual(query['scope'], [web.SCOPES])
