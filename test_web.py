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


class PlayerResponseTests(unittest.TestCase):
    @patch('spotify_web.build_opener')
    @patch('spotify_web.Vault')
    def test_skip_accepts_success_without_json(self, vault, opener):
        vault.return_value.read.return_value = dict(expires=10**10, access='test')
        connection = opener.return_value.open
        response = connection.return_value.__enter__.return_value
        for action, body in [('previous', b'OK'), ('next', b' '), ('previous', b'')]:
            response.read.return_value = body
            self.assertEqual(web.run('control:' + action), dict(connected=True))
        response.read.assert_not_called()
        response.read.return_value = b'{"device": {"name": "TV"}}'
        self.assertEqual(web.run('state')['device'], 'TV')
        connection.side_effect = HTTPError('', 403, '', {}, None)
        self.assertIn('error', web.run('control:next'))

    @patch('spotify_web.build_opener')
    @patch('spotify_web.Vault')
    def test_timeout_does_not_repeat_skip(self, vault, opener):
        vault.return_value.read.return_value = dict(expires=10**10, access='test')
        connection = opener.return_value.open
        connection.side_effect = TimeoutError()
        result = web.run('control:previous')
        self.assertTrue(result['uncertain'])
        self.assertIn('error', result)
        connection.assert_called_once()


@patch('spotify_web.time.sleep', return_value=None)
class AdvanceTests(unittest.TestCase):
    def setUp(self):
        self.order = ['spotify:track:' + letter * 22 for letter in 'ABCBD']
        self.context = 'spotify:album:' + 'X' * 22
        self.volume = 65
        self.device = dict(id='tv', supports_volume=True)
        self.writes = []
        self.index = 0
        self.shuffle = False
        self.ignore_volume = False
        self.fail_next = False

    def send(self, path, method='GET', body=None, **params):
        if path == '/me/player':
            return dict(device=dict(self.device, volume_percent=self.volume), shuffle_state=self.shuffle,
                        item=dict(uri=self.order[self.index]), context=dict(uri=self.context))
        if path == '/me/player/queue':
            return dict(currently_playing=dict(uri=self.order[self.index]),
                        queue=[dict(uri=x) for x in self.order[self.index + 1:]])
        if path.startswith('/albums/'):
            return dict(items=[dict(uri=x) for x in self.order])
        if path.startswith('/playlists/'):
            return dict(items=[dict(item=dict(uri=x)) for x in self.order])
        self.assertEqual(params['device_id'], 'tv')
        self.writes.append((path.split('/')[-1], params.get('volume_percent', body)))
        if path == '/me/player/volume' and not self.ignore_volume:
            self.volume = params['volume_percent']
        if path == '/me/player/next':
            if self.fail_next:
                raise TimeoutError()
            self.index += 1
        return {}

    def jump(self, steps=3):
        web.advance(self.send, steps, web.queue_key(self.order))

    def test_direct_position_in_context(self, sleep):
        for kind in ['album', 'playlist']:
            self.context = 'spotify:' + kind + ':' + 'X' * 22
            self.writes.clear()
            self.jump()
            self.assertEqual(self.writes, [('play', dict(context_uri=self.context, offset=dict(position=3)))])

    def test_manual_item_after_target_stays_in_queue(self, sleep):
        def mixed(path, *args, **kwargs):
            if path.startswith('/albums/'):
                return dict(items=[dict(uri=x) for x in self.order[:-1]])
            return self.send(path, *args, **kwargs)
        web.advance(mixed, 2, web.queue_key(self.order))
        self.assertEqual(self.writes, [('volume', 0), ('next', None), ('next', None), ('volume', 65)])

    def test_restore_after_connection_recovers(self, sleep):
        def unstable(path, *args, **kwargs):
            if path == '/me/player/volume' and kwargs['volume_percent'] and self.fail_next:
                self.fail_next = False
                raise TimeoutError()
            return self.send(path, *args, **kwargs)
        self.fail_next = True
        self.volume = 0
        web.restore_volume(unstable, 'tv', 65)
        self.assertEqual(self.volume, 65)

    def test_next_without_volume_control(self, sleep):
        self.device['supports_volume'] = False
        self.jump(1)
        self.assertEqual(self.writes, [('next', None)])

    def test_shuffle_silent_and_restore(self, sleep):
        self.shuffle = True
        self.jump()
        self.assertEqual(self.writes, [('volume', 0)] + [('next', None)] * 3 + [('volume', 65)])
        self.assertEqual(self.index, 3)

    def test_no_unmuting_already_silent_player(self, sleep):
        self.context = ''
        self.volume = 0
        self.jump()
        self.assertEqual(self.writes, [('next', None)] * 3)

    def test_no_audible_fallback(self, sleep):
        self.context = ''
        self.device['supports_volume'] = False
        with self.assertRaises(web.Problem):
            self.jump()
        self.assertEqual(self.writes, [])
        self.device['supports_volume'] = True
        self.ignore_volume = True
        with self.assertRaises(web.Problem):
            self.jump()
        self.assertEqual(self.index, 0)
        self.assertEqual(self.volume, 65)

    def test_restore_on_timeout(self, sleep):
        self.context = ''
        self.fail_next = True
        with self.assertRaises(TimeoutError):
            self.jump()
        self.assertEqual(self.writes, [('volume', 0), ('next', None), ('volume', 65)])

    def test_stale_queue(self, sleep):
        with self.assertRaises(web.Problem):
            web.advance(self.send, 3, web.queue_key(self.order[1:]))
        self.assertEqual(self.writes, [])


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

    @patch('local_player.forget')
    def test_offline(self, forget):
        self.vault.read.return_value = None
        self.assertEqual(player.run('web:queue'), {'connected': False})
        self.fetch.assert_not_called()
        self.assertEqual(web.run('disconnect'), {'connected': False})
        self.vault.clear.assert_called_once()
        forget.assert_called_once()

    @patch('player.call')
    def test_remote_without_desktop(self, local):
        self.fetch.return_value = dict(device=dict(name='Projetor', supports_volume=True, volume_percent=64),
                                       is_playing=True, progress_ms=23000, repeat_state='context', shuffle_state=False,
                                       item=dict(name='Mar', artists=[dict(name='Sol')], duration_ms=173612,
                                                 uri=self.uri, album=dict(name='Dia', images=[dict(url='cover')])))
        state = player.run('bar')
        self.assertEqual([state[k] for k in ('device', 'volume', 'position', 'length', 'duration', 'artist',
                                             'title', 'art', 'repeat', 'url')],
                         ['Projetor', 64, 23, 173, 173612, 'Sol', 'Mar', 'cover', 'Playlist', self.uri])
        self.assertTrue(state['connected'] and state['playing'] and state['seekable'])
        self.fetch.return_value = {}
        self.assertEqual(player.run('bar'), dict(connected=True, active=False))
        local.assert_not_called()

    def test_remote_limits(self):
        self.fetch.return_value = dict(device=dict(name='TV', supports_volume=False, volume_percent=0),
                                       actions=dict(disallows=dict(seeking=True, toggling_shuffle=True)),
                                       item=dict(name='Episódio', show=dict(publisher='Rádio'), duration_ms=12000),
                                       shuffle_state=True, progress_ms=None)
        state = player.run('bar')
        self.assertEqual(state['artist'], 'Rádio')
        self.assertFalse(state['seekable'])
        self.assertIsNone(state['volume'])
        self.assertIsNone(state['shuffle'])
        self.fetch.return_value = dict(device=dict(is_restricted=True), item=None, repeat_state='track')
        state = player.run('bar')
        self.assertTrue(state['restricted'])
        self.assertIsNone(state['repeat'])

    def test_remote_commands(self):
        for action, expected in [('next', 'next'), ('previous', 'previous'), ('pause', 'pause'), ('play', 'play'),
                                 ('volume:0', 'volume?volume_percent=0'), ('seek:42', 'seek?position_ms=42'),
                                 ('shuffle:false', 'shuffle?state=false'), ('repeat:context', 'repeat?state=context')]:
            self.assertEqual(player.run('web:control:' + action), dict(connected=True))
            req = self.fetch.call_args.args[0]
            self.assertEqual(req.method, 'POST' if action in ('next', 'previous') else 'PUT')
            self.assertEqual(req.full_url, web.PLAYER + '/' + expected)
        self.fetch.reset_mock()
        for action in ('volume:101', 'seek:-1', 'repeat:true', 'next:extra', 'shuffle:on'):
            self.assertIn('error', web.run('control:' + action))
        self.fetch.assert_not_called()

    @patch('player.call')
    def test_remote_error_does_not_switch_device(self, local):
        self.fetch.side_effect = HTTPError('', 429, '', {'Retry-After': '95'}, None)
        self.assertEqual(player.run('bar')['retry'], 95)
        self.fetch.side_effect = OSError()
        self.assertIn('error', player.run('bar'))
        local.assert_not_called()

    def test_items(self):
        self.fetch.return_value = {'queue': [
            dict(uri=self.uri, name='Farol', artists=[{'name': 'A'}, {'name': 'B'}], duration_ms=179999),
            dict(uri=self.uri, is_playable=False), dict(uri='spotify:episode:' + 'C' * 22), None]}
        songs = web.run('queue')['items']
        self.assertEqual(songs[0], dict(art='', uri=self.uri, title='Farol', artist='A, B', seconds=179))
        self.assertEqual([s['uri'] for s in songs[1:]], ['', ''])
        self.assertEqual(self.fetch.call_args.args[0].full_url, web.PLAYER + '/queue')

    def test_queue_positions(self):
        current = 'spotify:track:' + 'A' * 22
        episode = 'spotify:episode:' + 'C' * 22
        self.fetch.return_value = dict(currently_playing=dict(uri=current),
                                       queue=[dict(uri=self.uri), None, dict(uri=episode), dict(uri=self.uri)])
        queue = web.run('queue')
        self.assertEqual(queue['key'], web.queue_key([current, self.uri, None, episode, self.uri]))
        self.assertEqual(queue['positions'], [1, 3, 4])
        self.assertEqual([item['uri'] for item in queue['items']], [self.uri, '', self.uri])

    def test_selection(self):
        self.assertIn('error', web.run('select:spotify:track:bad'))
        self.fetch.assert_not_called()
        self.assertTrue(web.run('select:' + self.uri)['played'])
        request = self.fetch.call_args.args[0]
        self.assertEqual((request.method, request.full_url), ('PUT', web.PLAYER + '/play'))
        self.assertEqual(json.loads(request.data), {'uris': [self.uri]})

    def test_search_and_history(self):
        song = dict(name='Luz', uri=self.uri)
        self.fetch.return_value = dict(tracks=dict(items=[song]))
        self.assertEqual(web.run('search:Sol & Lua: ao vivo')['items'][0]['uri'], self.uri)
        params = parse_qs(urlsplit(self.fetch.call_args.args[0].full_url).query)
        self.assertEqual(params, dict(type=['track'], limit=['10'], q=['Sol & Lua: ao vivo']))
        self.fetch.return_value = dict(items=[dict(track=song)])
        self.assertEqual(web.run('history')['items'][0]['title'], 'Luz')

    def test_list_artwork(self):
        images = [dict(url='large', width=640), dict(url='small', width=64)]
        track = dict(uri=self.uri, album=dict(images=images))
        self.fetch.return_value = dict(queue=[track, dict(images=images), dict(album=None)])
        self.assertEqual([item['art'] for item in web.run('queue')['items']], ['small', 'small', ''])
        identifier = 'c' * 22
        self.fetch.return_value = dict(items=[dict(id=identifier, name='Cais', images=images)])
        self.assertEqual(web.run('library:0')['items'][0]['art'], 'small')
        self.fetch.return_value = dict(images=images)
        self.assertEqual(web.run('pin-art:' + identifier)['art'], 'small')
        self.assertEqual(self.fetch.call_args.args[0].full_url, web.API + '/playlists/' + identifier + '?fields=images')
        self.assertIn('error', web.run('pin-art:bad'))

    def test_account_playlists(self):
        identifier = 'c' * 22
        self.fetch.return_value = dict(items=[None, dict(id=identifier, name='Cais')], next='next')
        result = web.run('library:50')
        self.assertTrue(result['more'])
        self.assertEqual(result['items'], [dict(id=identifier, title='Cais', art='')])
        self.assertIn('offset=50', self.fetch.call_args.args[0].full_url)
        web.run('playlist:' + identifier)
        self.assertEqual(json.loads(self.fetch.call_args.args[0].data),
                         {'context_uri': 'spotify:playlist:' + identifier})

    def test_devices(self):
        self.fetch.return_value = dict(devices=[
            dict(id=None, name='TV', type='TV', is_active=False, is_restricted=False)])
        self.assertTrue(web.run('devices')['items'][0]['restricted'])
        web.run('transfer:mobile')
        request = self.fetch.call_args.args[0]
        self.assertEqual((request.method, request.full_url), ('PUT', web.PLAYER))
        self.assertEqual(json.loads(request.data), dict(device_ids=['mobile']))

    def test_library_and_queue(self):
        self.fetch.return_value = [True]
        self.assertTrue(web.run('liked:' + self.uri)['liked'])
        for action, method in [('like', 'PUT'), ('unlike', 'DELETE'), ('enqueue', 'POST')]:
            result = web.run(action + ':' + self.uri)
            self.assertNotIn('error', result)
            request = self.fetch.call_args.args[0]
            url = urlsplit(request.full_url)
            self.assertEqual(request.method, method)
            self.assertEqual(url.path, '/v1/me/player/queue' if method == 'POST' else '/v1/me/library')
            self.assertEqual(parse_qs(url.query), {'uri' if method == 'POST' else 'uris': [self.uri]})

    def test_invalid_commands(self):
        for action in ('transfer:', 'library:-1', 'search: ', 'select:foo', 'enqueue:bad', 'like:bad'):
            self.assertIn('error', web.run(action))
        self.fetch.assert_not_called()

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
