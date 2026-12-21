import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from gi.repository import Gio, GLib

NAME = 'org.mpris.MediaPlayer2.spotify'
PATH = '/org/mpris/MediaPlayer2'
PLAYER = 'org.mpris.MediaPlayer2.Player'
PROPS = 'org.freedesktop.DBus.Properties'
DATA = Path(__file__).resolve().parents[2] / 'data/spotify-mini'


def bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def call(interface, method, signature=None, *args):
    params = GLib.Variant(signature, args) if signature else None
    return bus().call_sync(NAME, PATH, interface, method, params, None,
                           Gio.DBusCallFlags.NO_AUTO_START, 2500, None).unpack()


def wait_change():
    loop = GLib.MainLoop()
    connection = bus()

    def changed(*args):
        loop.quit()
        return False

    for sender, interface, signal, path, arg in [
        (NAME, PROPS, 'PropertiesChanged', PATH, PLAYER),
        (NAME, PLAYER, 'Seeked', PATH, None),
        ('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', None, NAME)
    ]:
        connection.signal_subscribe(sender, interface, signal, path, arg,
                                    Gio.DBusSignalFlags.NONE, changed)
    GLib.timeout_add_seconds(12, changed)
    loop.run()


def cover(url):
    match = re.fullmatch(r'https://i\.scdn\.co/image/([a-fA-F0-9]{40,64})', url)
    if not match:
        return ''
    folder = DATA / 'art'
    path = folder / (match[1] + '.jpg')
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(['curl', '-fsS', '--max-time', '5', '--max-filesize',
                                 '3000000', url], capture_output=True)
        if result.returncode or not result.stdout.startswith(b'\xff\xd8'):
            return ''
        path.write_bytes(result.stdout)
        files = [p for p in folder.glob('*.jpg') if re.fullmatch('[a-fA-F0-9]{40,64}', p.stem)]
        for old in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[8:]:
            old.unlink(missing_ok=True)
    return 'data/spotify-mini/art/' + path.name


def thumbnail(url):
    if not re.fullmatch(r'https://(?:(?:i|mosaic)\.scdn\.co|image-cdn-[a-z]+\.spotifycdn\.com|'
                        r'images-ak\.spotifycdn\.com|image-cdn\.spotifycdn\.com)/[a-zA-Z0-9/_-]{10,512}', url):
        return ''
    folder = DATA / 'thumbs'
    name = hashlib.sha256(url.encode()).hexdigest()
    for ext in ('jpg', 'webp', 'png'):
        path = folder / f'{name}.{ext}'
        if path.is_file():
            path.touch()
            return 'data/spotify-mini/thumbs/' + path.name
    result = subprocess.run(['curl', '-fsS', '--max-time', '5', '--max-filesize', '3000000', url],
                            capture_output=True)
    data = result.stdout
    if result.returncode:
        return ''
    if data.startswith(b'\xff\xd8'):
        ext = 'jpg'
    elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        ext = 'webp'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'):
        ext = 'png'
    else:
        return ''
    path = folder / f'{name}.{ext}'
    temp = folder / f'{name}.{os.getpid()}.tmp'
    temp.write_bytes(data)
    temp.replace(path)
    return 'data/spotify-mini/thumbs/' + path.name


def thumbnails(urls):
    from concurrent.futures import ThreadPoolExecutor

    folder = DATA / 'thumbs'
    folder.mkdir(parents=True, exist_ok=True)
    urls = list(dict.fromkeys(urls[:6]))
    with ThreadPoolExecutor(max_workers=4) as pool:
        paths = dict(zip(urls, pool.map(thumbnail, urls)))
    files = [p for p in folder.iterdir() if re.fullmatch(r'[0-9a-f]{64}\.(jpg|webp|png)', p.name)]
    for old in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[100:]:
        old.unlink(missing_ok=True)
    return paths


def launch(uri):
    if not re.fullmatch(r'spotify:(search|collection:tracks|(?:playlist|track|episode):[A-Za-z0-9]{22})', uri):
        raise ValueError(uri)
    command = ['spotify', uri] if shutil.which('spotify') else ['xdg-open', uri]
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def unavailable(error):
    return 'ServiceUnknown' in str(error) or 'NameHasNoOwner' in str(error)


def minimize_spotify():
    if not os.environ.get('DISPLAY'):
        return
    os.environ['GDK_BACKEND'] = 'x11'
    import gi
    try:
        gi.require_version('Wnck', '3.0')
        gi.require_version('Gdk', '3.0')
        from gi.repository import Gdk, Wnck
    except (ValueError, ImportError):
        return
    if not Gdk.Display.get_default():
        return
    pid, = bus().call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                           'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                           GLib.Variant('(s)', (NAME,)), None, Gio.DBusCallFlags.NONE,
                           300, None).unpack()
    screen = Wnck.Screen.get_default()
    screen.force_update()
    if minimize_active(screen.get_active_window(), pid):
        Gdk.flush()


def minimize_active(window, pid):
    if window and window.get_pid() == pid and window.get_class_group_name() == 'Spotify':
        window.minimize()
        return True
    return False


def run(action):
    if action == 'setup':
        Gio.AppInfo.launch_default_for_uri('https://github.com/shovelcheco2/herdr-spotify-mini-linux#fila-opcional', None)
        return {}
    if action.startswith('web:'):
        from spotify_web import run as web
        return web(action[4:])
    if action == 'minimize-spotify':
        minimize_spotify()
        return {}
    if action.startswith('play:'):
        if not re.fullmatch(r'play:playlist:[A-Za-z0-9]{22}', action):
            raise ValueError(action)
        uri = 'spotify:' + action.removeprefix('play:')
        try:
            call(PLAYER, 'OpenUri', '(s)', uri)
        except GLib.Error as error:
            if not unavailable(error):
                raise
            launch(uri)
        return {}
    if action.startswith('spotify:'):
        launch(action)
        return {}
    if action.startswith('thumbs:'):
        return thumbnails(json.loads(action[7:]))
    if action.startswith('art:'):
        return cover(action[4:])
    if action == 'wait':
        wait_change()
    if action in ('bar', 'wait'):
        from spotify_web import run as web
        remote = web('state')
        if remote['connected']:
            return remote
    try:
        state = call(PROPS, 'GetAll', '(s)', PLAYER)[0]
    except GLib.Error as error:
        if unavailable(error):
            return {}
        raise
    if re.fullmatch(r'seek:[0-9]{1,4}', action):
        meta = state.get('Metadata', {})
        length = meta.get('mpris:length', 0)
        if not state.get('CanSeek') or not length:
            raise ValueError(action)
        target = min(length - 1, int(action[5:]) * length // 1000)
        call(PLAYER, 'Seek', '(x)', target - state['Position'])
        return {}
    if action == 'shuffle':
        call(PROPS, 'Set', '(ssv)', PLAYER, 'Shuffle', GLib.Variant('b', not state['Shuffle']))
        return {}
    if action == 'repeat':
        mode = {'None': 'Playlist', 'Playlist': 'Track', 'Track': 'None'}[state['LoopStatus']]
        call(PROPS, 'Set', '(ssv)', PLAYER, 'LoopStatus', GLib.Variant('s', mode))
        return {}
    if action in ('Previous', 'Next', 'PlayPause'):
        call(PLAYER, action)
        return {}
    if action in ('+', '-') or re.fullmatch(r'volume:\d{1,3}', action):
        volume = (int(action[7:]) / 100 if action.startswith('volume:')
                  else state['Volume'] + (0.1 if action == '+' else -0.1))
        call(PROPS, 'Set', '(ssv)', PLAYER, 'Volume', GLib.Variant('d', max(0., min(1., volume))))
        return {}
    if action not in ('bar', 'wait'):
        raise ValueError(action)
    meta = state.get('Metadata', {})
    artist = meta.get('xesam:artist', [])
    url = meta.get('xesam:url') or str(meta.get('mpris:trackid', ''))
    return dict(active=True, playing=state.get('PlaybackStatus') == 'Playing',
                seekable=state.get('CanSeek', False), shuffle=state.get('Shuffle'), repeat=state.get('LoopStatus'),
                title=meta.get('xesam:title', ''), artist=', '.join(artist) if isinstance(artist, list) else artist,
                album=meta.get('xesam:album', ''), url=url,
                volume=round(state['Volume'] * 100) if 'Volume' in state else None,
                position=max(0, state.get('Position', 0)) // 1000000,
                length=meta.get('mpris:length', 0) // 1000000,
                art=meta.get('mpris:artUrl', ''))


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1])))
