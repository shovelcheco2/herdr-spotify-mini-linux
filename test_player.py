import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from atalhos import configure
from unittest.mock import Mock, patch

import player


class PlayerTests(unittest.TestCase):
    def setUp(self):
        local = patch('spotify_web.run', return_value={'connected': False})
        local.start()
        self.addCleanup(local.stop)

    @patch('player.call')
    def test_metadata(self, call):
        call.return_value = [{'PlaybackStatus': 'Playing', 'Position': 84000000, 'Volume': .6,
                              'Metadata': {'xesam:artist': ['A', 'B'], 'mpris:length': 334000000}}]
        song = player.run('bar')
        self.assertEqual((song['position'], song['length'], song['volume']), (84, 334, 60))
        self.assertTrue(song['playing'])
        self.assertEqual(song['artist'], 'A, B')

    @patch('player.call', return_value=[{}])
    def test_no_track(self, call):
        self.assertFalse(player.run('bar')['playing'])
        self.assertIsNone(player.run('bar')['volume'])

    @patch('player.call')
    def test_controls(self, call):
        call.return_value = [{'Volume': .95}]
        for action in ('Previous', 'PlayPause', 'Next'):
            player.run(action)
            call.assert_called_with(player.PLAYER, action)
        for action, expected in [('+', 1), ('-', .85), ('volume:31', .31), ('volume:0', 0)]:
            player.run(action)
            self.assertAlmostEqual(call.call_args.args[-1].unpack(), expected)

    @patch('player.subprocess.Popen')
    def test_links(self, popen):
        for bad in ['spotify:collection:playlists', 'spotify:playlist:x', 'spotify:track:../', 'spotify:search;']:
            with self.assertRaises(ValueError):
                player.launch(bad)
        popen.assert_not_called()
        for uri in ['spotify:search', 'spotify:collection:tracks', 'spotify:playlist:' + 'a' * 22]:
            player.launch(uri)
            self.assertEqual(popen.call_args.args[0][-1], uri)

    @patch('player.launch')
    @patch('player.call')
    def test_playlist_clicks(self, call, launch):
        playlist = 'playlist:' + 'a' * 22
        player.run('play:' + playlist)
        call.assert_called_once_with(player.PLAYER, 'OpenUri', '(s)', 'spotify:' + playlist)
        launch.assert_not_called()
        player.run('spotify:' + playlist)
        launch.assert_called_once_with('spotify:' + playlist)
        self.assertEqual(call.call_count, 1)
        with self.assertRaises(ValueError):
            player.run('play:playlist:bad')

    @patch('player.launch')
    @patch('player.call')
    def test_playlist_without_player(self, call, launch):
        playlist = 'playlist:' + 'b' * 22
        call.side_effect = player.GLib.Error('ServiceUnknown')
        player.run('play:' + playlist)
        launch.assert_called_once_with('spotify:' + playlist)
        call.side_effect = player.GLib.Error('Timeout')
        with self.assertRaises(player.GLib.Error):
            player.run('play:' + playlist)
        self.assertEqual(launch.call_count, 1)

    def test_minimize_only_active_spotify(self):
        window = Mock()
        window.get_pid.return_value = 42
        window.get_class_group_name.return_value = 'Spotify'
        self.assertFalse(player.minimize_active(None, 42))
        self.assertFalse(player.minimize_active(window, 41))
        window.get_class_group_name.return_value = 'Other'
        self.assertFalse(player.minimize_active(window, 42))
        window.minimize.assert_not_called()
        window.get_class_group_name.return_value = 'Spotify'
        self.assertTrue(player.minimize_active(window, 42))
        window.minimize.assert_called_once_with()

    @patch('player.call')
    def test_progress(self, call):
        call.return_value = [dict(CanSeek=True, Position=60000000, Metadata={'mpris:length': 180000000})]
        player.run('seek:500')
        call.assert_called_with(player.PLAYER, 'Seek', '(x)', 30000000)
        player.run('seek:0')
        call.assert_called_with(player.PLAYER, 'Seek', '(x)', -60000000)
        player.run('seek:1000')
        call.assert_called_with(player.PLAYER, 'Seek', '(x)', 119999999)

    @patch('player.call')
    def test_modes(self, call):
        for mode, expected in [('None', 'Playlist'), ('Playlist', 'Track'), ('Track', 'None')]:
            call.return_value = [dict(LoopStatus=mode, Shuffle=False)]
            player.run('repeat')
            self.assertEqual(call.call_args.args[-1].unpack(), expected)
        player.run('shuffle')
        self.assertTrue(call.call_args.args[-1].unpack())

    @patch('player.subprocess.run')
    def test_thumbnails(self, run):
        with TemporaryDirectory() as folder, patch('player.DATA', Path(folder)):
            url = 'https://mosaic.scdn.co/60/' + 'a' * 160
            run.return_value = Mock(returncode=0, stdout=b'\xff\xd8test')
            paths = player.run('thumbs:' + json.dumps([url, url, 'file:///etc/passwd']))
            self.assertEqual(paths['file:///etc/passwd'], '')
            self.assertTrue(paths[url].endswith('.jpg'))
            self.assertEqual(player.thumbnails([url])[url], paths[url])
            run.assert_called_once()
            run.return_value.stdout = b'RIFF1234WEBP'
            cdn = 'https://image-cdn-ak.spotifycdn.com/image/' + 'b' * 40
            self.assertTrue(player.thumbnails([cdn])[cdn].endswith('.webp'))
            run.return_value.stdout = b'not an image'
            self.assertEqual(player.thumbnail(url + 'a'), '')

    def test_thumbnail_cache_limit(self):
        with TemporaryDirectory() as folder, patch('player.DATA', Path(folder)):
            cache = Path(folder) / 'thumbs'
            cache.mkdir()
            for i in range(103):
                (cache / f'{i:064x}.jpg').touch()
            player.thumbnails([])
            self.assertEqual(len(list(cache.iterdir())), 100)

    def test_cover(self):
        self.assertEqual(player.cover('file:///tmp/x'), '')
        self.assertEqual(player.cover('https://i.scdn.co/image/../../x'), '')


class ShortcutTests(unittest.TestCase):
    def test_existing_keys(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'keys.json'
            data = {'global': {'ctrl-alt-shift-p': 'app.palette'}, 'terminal': {'ctrl-alt-shift-l': 'terminal'}}
            path.write_text(json.dumps(data))
            configure(path, False)
            keys = json.loads(path.read_text())['global']
            self.assertEqual(keys['ctrl-alt-shift-m'], 'spotify-mini.abrir')
            self.assertEqual(keys['ctrl-alt-shift-p'], 'app.palette')
            self.assertNotIn('ctrl-alt-shift-l', keys)
            configure(path, True)
            self.assertEqual(json.loads(path.read_text()), data)
