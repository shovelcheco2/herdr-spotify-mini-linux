import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from atalhos import configure
from unittest.mock import patch

import player


class PlayerTests(unittest.TestCase):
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
