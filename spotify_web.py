import base64
import hashlib
import json
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from gi.repository import Gio, GLib

CALLBACK = 'http://127.0.0.1:43821/callback'
SCOPES = ('user-read-playback-state user-modify-playback-state user-read-recently-played '
          'user-library-read user-library-modify playlist-read-private playlist-read-collaborative')
TOKEN = 'https://accounts.spotify.com/api/token'
API = 'https://api.spotify.com/v1'
PLAYER = API + '/me/player'
TRACK = re.compile(r'spotify:track:[a-zA-Z0-9]{22}')


class Problem(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(request):
    with build_opener(NoRedirect).open(request, timeout=10) as response:
        if request.full_url.startswith(PLAYER) and request.get_method() != 'GET':
            return {}
        data = response.read()
        return json.loads(data) if data else {}


class Vault:
    def __init__(self):
        import gi
        try:
            gi.require_version('Secret', '1')
            from gi.repository import Secret
        except (ValueError, ImportError):
            raise Problem('Instale gir1.2-secret-1 para usar a fila.') from None
        self.secret = Secret
        self.schema = Secret.Schema.new('io.github.shovelcheco2.SpotifyMini',
                                        Secret.SchemaFlags.NONE,
                                        {'service': Secret.SchemaAttributeType.STRING})
        self.attrs = {'service': 'spotify-mini'}

    def read(self):
        value = self.secret.password_lookup_sync(self.schema, self.attrs, None)
        return json.loads(value) if value else None

    def write(self, session):
        if not self.secret.password_store_sync(self.schema, self.attrs, None,
                                               'Spotify Mini · Herdr', json.dumps(session), None):
            raise Problem('Não foi possível salvar a autorização no cofre.')

    def clear(self):
        self.secret.password_clear_sync(self.schema, self.attrs, None)


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query)
        state = params.get('state', [''])[0]
        if (self.headers.get('Host') != urlsplit(CALLBACK).netloc or
                url.path != '/callback' or not secrets.compare_digest(state.encode(), self.server.state.encode())):
            self.send_error(400)
            return
        self.server.code = params.get('code', [''])[0]
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write('Volte ao Herdr para conferir a conexão com o Spotify.'.encode())


class Loopback(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(3)
        return sock, addr

    def handle_error(self, request, client_address):
        pass


def authorize(client):
    if not re.fullmatch('[0-9a-fA-F]{32}', client):
        raise Problem('Confira o Client ID no painel do Spotify.')
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    try:
        server = Loopback(('127.0.0.1', urlsplit(CALLBACK).port), Callback)
    except OSError:
        raise Problem('Porta 43821 ocupada. Tente novamente em instantes.') from None
    with server:
        server.state = secrets.token_urlsafe(32)
        server.code = None
        query = urlencode(dict(client_id=client, response_type='code', redirect_uri=CALLBACK,
                               state=server.state, scope=SCOPES, code_challenge=challenge,
                               code_challenge_method='S256'))
        Gio.AppInfo.launch_default_for_uri('https://accounts.spotify.com/authorize?' + query, None)
        deadline = time.monotonic() + 180
        server.timeout = 1
        while server.code is None and time.monotonic() < deadline:
            server.handle_request()
        if not server.code:
            raise Problem('Autorização cancelada ou expirada.')
    return exchange(client, grant_type='authorization_code', code=server.code,
                    redirect_uri=CALLBACK, code_verifier=verifier)


def exchange(client, **fields):
    try:
        data = fetch(Request(TOKEN, urlencode(dict(client_id=client, **fields)).encode()))
    except HTTPError as error:
        if error.code in (400, 401):
            raise Problem('Revise o Client ID e a URL de retorno e reconecte.') from None
        raise
    refresh = data.get('refresh_token') or fields.get('refresh_token')
    if not refresh or not data.get('access_token'):
        raise Problem('Autorização incompleta. Conecte novamente.')
    return dict(client=client, access=data['access_token'], refresh=refresh,
                expires=time.time() + data['expires_in'] - 60)


def api(vault, session, path, method='GET', body=None, **params):
    url = API + path + ('?' + urlencode(params) if params else '')
    for attempt in range(2):
        if attempt or session['expires'] <= time.time():
            session.update(exchange(session['client'], grant_type='refresh_token', refresh_token=session['refresh']))
            vault.write(session)
        headers = {'Authorization': 'Bearer ' + session['access']}
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode()
        request = Request(url, data, headers, method=method)
        try:
            return fetch(request)
        except HTTPError as error:
            if error.code != 401 or attempt:
                raise


def artwork(entry):
    images = entry.get('images') or (entry.get('album') or {}).get('images') or []
    urls = [image for image in images if image and image.get('url')]
    return min(urls, key=lambda image: image.get('width') or 10000)['url'] if urls else ''


def items(data):
    result = []
    for entry in data.get('queue') or []:
        if not entry:
            continue
        artists = ', '.join(a['name'] for a in entry.get('artists') or [])
        uri = entry.get('uri') or ''
        playable = TRACK.fullmatch(uri) and entry.get('is_playable') is not False and not entry.get('is_local')
        result.append(dict(art=artwork(entry), title=entry.get('name') or 'Sem título', artist=artists or 'Spotify',
                           seconds=(entry.get('duration_ms') or 0) // 1000, uri=uri if playable else ''))
    return result


def run(action):
    connected = False
    try:
        vault = Vault()
        if action == 'disconnect':
            from local_player import forget
            forget()
            vault.clear()
            return dict(connected=False)
        if action.startswith('connect:'):
            session = authorize(action.removeprefix('connect:'))
            vault.write(session)
        else:
            session = vault.read()
        if not session:
            return dict(connected=False)
        connected = True
        if action.startswith('connect:'):
            action = 'queue'
        return dict(connected=True, **dispatch(action, vault, session))
    except HTTPError as error:
        if error.code == 429:
            delay = (error.headers or {}).get('Retry-After', '30')
            return dict(connected=connected, error='Limite do Spotify atingido. Tente mais tarde.',
                        retry=int(delay) if delay.isdigit() else 30)
        if error.code == 403 and action.startswith('control:'):
            return dict(connected=True, error='O Spotify não permitiu esse controle no aparelho ativo.')
        message = {401: 'Acesso expirado. Desconecte e reconecte.',
                   403: 'Confira o Premium e reconecte em Conta para liberar o acesso.',
                   404: 'Inicie a reprodução em um dispositivo Spotify.'}.get(error.code, 'Spotify indisponível.')
    except Problem as error:
        message = str(error)
    except GLib.Error:
        message = 'Confira o cofre de senhas e o navegador da sessão.'
    except OSError:
        if action in ('control:previous', 'control:next'):
            return dict(connected=True, uncertain=True, error='Não foi possível confirmar a troca de faixa.')
        message = 'Falha ao consultar o Spotify. Verifique a conexão.'
    except (ValueError, KeyError, TypeError):
        message = 'Resposta inválida do Spotify.'
    return dict(connected=connected or action == 'disconnect', error=message)


def playback(data):
    device = data.get('device') or {}
    if not device:
        return dict(active=False)
    item = data.get('item') or {}
    album = item.get('album') or item.get('show') or {}
    images = item.get('images') or album.get('images') or []
    artist = ', '.join(a['name'] for a in item.get('artists') or [])
    blocked = (data.get('actions') or {}).get('disallows') or {}
    restricted = device.get('is_restricted', False)
    playing = data.get('is_playing', False)
    duration = item.get('duration_ms') or 0
    repeat = {'off': 'None', 'context': 'Playlist', 'track': 'Track'}.get(data.get('repeat_state'))
    if restricted or (blocked.get('toggling_repeat_context') and blocked.get('toggling_repeat_track')):
        repeat = None
    return dict(active=True, playing=playing, device=device.get('name') or device.get('type'),
                restricted=restricted, blocked=blocked, title=item.get('name') or '',
                artist=artist or album.get('publisher') or '', album=album.get('name') or '',
                url=item.get('uri') or '', art=images[0]['url'] if images else '',
                seekable=bool(duration and not restricted and not blocked.get('seeking')),
                position=(data.get('progress_ms') or 0) // 1000, length=duration // 1000, duration=duration,
                volume=device.get('volume_percent') if device.get('supports_volume') and not restricted else None,
                shuffle=None if restricted or blocked.get('toggling_shuffle') else data.get('shuffle_state'),
                repeat=repeat)


def control(send, action):
    cmd, _, value = action.partition(':')
    if action in ('next', 'previous'):
        send('/me/player/' + action, 'POST')
    elif action in ('play', 'pause'):
        send('/me/player/' + action, 'PUT')
    elif cmd == 'seek' and re.fullmatch('[0-9]{1,10}', value):
        send('/me/player/seek', 'PUT', position_ms=int(value))
    elif cmd == 'volume' and re.fullmatch('[0-9]{1,3}', value) and int(value) <= 100:
        send('/me/player/volume', 'PUT', volume_percent=int(value))
    elif cmd == 'shuffle' and value in ('true', 'false'):
        send('/me/player/shuffle', 'PUT', state=value)
    elif cmd == 'repeat' and value in ('off', 'track', 'context'):
        send('/me/player/repeat', 'PUT', state=value)
    else:
        raise Problem('Comando inválido.')
    return {}


def queue_order(data):
    return [(entry or {}).get('uri') for entry in [data.get('currently_playing'), *(data.get('queue') or [])]]


def queue_key(order):
    return hashlib.sha256(json.dumps(order).encode()).hexdigest()


def context_position(send, context, sequence, steps):
    match = re.fullmatch(r'spotify:(album|playlist):([a-zA-Z0-9]{22})', context)
    if not match:
        return None
    kind, identifier = match.groups()
    path = f'/albums/{identifier}/tracks' if kind == 'album' else f'/playlists/{identifier}/items'
    tracks = []
    for offset in range(0, 250, 50):
        try:
            page = send(path, limit=50, offset=offset)
        except HTTPError as error:
            if error.code in (400, 403, 404):
                return None
            raise
        for entry in page.get('items') or []:
            entry = entry or {}
            if kind == 'playlist':
                entry = entry.get('item') or entry.get('track') or {}
            tracks.append(entry.get('uri'))
        for start in range(len(tracks) - len(sequence) + 1):
            if tracks[start:start + len(sequence)] == sequence:
                return start + steps
        if not page.get('next'):
            break
    return None


def confirm_silence(send, device_id):
    for delay in (.15, .3, .6, 1):
        time.sleep(delay)
        device = send('/me/player').get('device') or {}
        if device.get('id') != device_id:
            break
        if device.get('volume_percent') == 0:
            return
    raise Problem('O aparelho não confirmou o silêncio. Salto cancelado.')


def restore_volume(send, device_id, volume):
    time.sleep(.4)
    for delay in (1, 2, 0):
        try:
            send('/me/player/volume', 'PUT', volume_percent=volume, device_id=device_id)
            return
        except HTTPError as error:
            if error.code == 429:
                retry = (error.headers or {}).get('Retry-After', '5')
                if not retry.isdigit() or int(retry) > 20:
                    break
                delay = max(delay, int(retry)) if delay else 0
        except OSError:
            pass
        time.sleep(delay)
    raise Problem(f'Confira o volume do aparelho. Não consegui restaurar os {volume}%.')


def skip_muted(send, device, order, steps):
    device_id = device.get('id')
    volume = device.get('volume_percent')
    if not device_id or volume is None or (volume and not device.get('supports_volume')):
        raise Problem('Este aparelho não permite silenciar o salto. A fila foi mantida.')
    deadline = time.monotonic() + 60
    try:
        if volume:
            send('/me/player/volume', 'PUT', volume_percent=0, device_id=device_id)
            confirm_silence(send, device_id)
        previous = queue_order(send('/me/player/queue'))
        if previous != order:
            raise Problem('A fila mudou. Confira as próximas músicas.')
        for index in range(1, steps + 1):
            if time.monotonic() >= deadline:
                raise Problem('O salto demorou demais. Confira a fila.')
            send('/me/player/next', 'POST', device_id=device_id)
            for delay in (.15, .35, .7, 1.2):
                time.sleep(delay)
                current = queue_order(send('/me/player/queue'))
                expected = order[index:steps + 2]
                if current[:len(expected)] == expected and current != previous:
                    previous = current
                    break
            else:
                raise Problem('O Spotify não confirmou a mudança de faixa. Confira a fila.')
    finally:
        if volume:
            restore_volume(send, device_id, volume)


def advance(send, steps, key):
    state = send('/me/player')
    device = state.get('device') or {}
    order = queue_order(send('/me/player/queue'))
    if (not 0 < steps < len(order) or queue_key(order) != key or not TRACK.fullmatch(order[steps] or '')
            or (state.get('item') or {}).get('uri') != order[0]):
        raise Problem('A fila mudou. Confira as próximas músicas.')
    blocked = (state.get('actions') or {}).get('disallows') or {}
    if not device or device.get('is_restricted') or blocked.get('skipping_next'):
        raise Problem('Confira o dispositivo ativo.')
    target = {'device_id': device['id']} if device.get('id') else {}
    if steps == 1:
        send('/me/player/next', 'POST', **target)
        return
    context = (state.get('context') or {}).get('uri') or ''
    if not state.get('shuffle_state'):
        position = context_position(send, context, order, steps)
        if position is not None:
            send('/me/player/play', 'PUT', {'context_uri': context, 'offset': {'position': position}}, **target)
            return
    skip_muted(send, device, order, steps)


def dispatch(action, vault, session):
    def send(path, method='GET', body=None, **params):
        return api(vault, session, path, method, body, **params)

    cmd, _, value = action.partition(':')
    if cmd == 'state':
        return playback(send('/me/player', additional_types='episode'))
    if cmd == 'control':
        return control(send, value)
    if cmd == 'account':
        return {}
    if cmd == 'queue':
        data = send('/me/player/queue')
        entries = data.get('queue') or []
        order = queue_order(data)
        positions = [i for i, entry in enumerate(entries, 1) if entry]
        return dict(items=items(data), key=queue_key(order), positions=positions)
    if cmd == 'advance' and re.fullmatch('[0-9]{1,3}:[0-9a-f]{64}', value):
        steps, key = value.split(':')
        advance(send, int(steps), key)
        return dict(played=True)
    if cmd == 'history':
        history = send('/me/player/recently-played', limit=50)
        return dict(items=items({'queue': [x.get('track') for x in history.get('items', []) if x]}))
    if cmd == 'search':
        if not value.strip() or len(value) > 200:
            raise Problem('Digite de 1 a 200 caracteres.')
        result = send('/search', q=value.strip(), type='track', limit=10)
        return dict(items=items({'queue': result.get('tracks', {}).get('items')}))
    if cmd == 'pin-art' and re.fullmatch('[A-Za-z0-9]{22}', value):
        return dict(art=artwork(send('/playlists/' + value, fields='images')))
    if cmd == 'library' and re.fullmatch('[0-9]{1,7}', value):
        data = send('/me/playlists', limit=50, offset=int(value))
        return dict(items=[dict(id=p['id'], title=p['name'], art=artwork(p)) for p in data.get('items', [])
                           if p and re.fullmatch('[A-Za-z0-9]{22}', p.get('id') or '')],
                    more=bool(data.get('next')))
    if action in ('local-auth', 'local', 'local-stop', 'local-forget', 'devices'):
        import local_player
        if action == 'local-auth':
            local_player.authorize()
            return dict(message='Autorizado. Pode fechar a aba e clicar em Tocar neste PC.')
        if action == 'local':
            local_player.play(send)
            return dict(message='Reprodução solicitada neste PC.')
        if action == 'local-stop':
            local_player.stop()
            return dict(message='Player local encerrado.')
        if action == 'local-forget':
            local_player.forget()
            return dict(message='Autorização local removida.')
        data = send('/me/player/devices')
        return dict(authorized=local_player.credentials().is_file(), running=local_player.running(),
                    localError=local_player.INCOMPATIBLE if local_player.failure().exists() else '',
                    items=[dict(id=d.get('id'), title=d['name'], kind=d['type'],
                                active=d['is_active'], restricted=d['is_restricted'] or not d.get('id'))
                           for d in data.get('devices', [])])
    if cmd == 'transfer' and re.fullmatch('[A-Za-z0-9._:-]{1,256}', value):
        send('/me/player', 'PUT', {'device_ids': [value]})
        return dict(message='Transferência solicitada.')
    if cmd == 'playlist' and re.fullmatch('[A-Za-z0-9]{22}', value):
        send('/me/player/play', 'PUT', {'context_uri': 'spotify:playlist:' + value})
        return dict(message='Reprodução solicitada.')
    if not TRACK.fullmatch(value):
        raise Problem('Faixa inválida.')
    if cmd == 'select':
        send('/me/player/play', 'PUT', {'uris': [value]})
        return dict(played=True, message='Reprodução solicitada.')
    if cmd == 'enqueue':
        send('/me/player/queue', 'POST', uri=value)
        return dict(message='Adicionada à fila.')
    if cmd == 'liked':
        saved = send('/me/library/contains', uris=value)
        if not isinstance(saved, list) or not saved:
            raise Problem('Não foi possível consultar suas curtidas.')
        return dict(liked=saved[0])
    if cmd in ('like', 'unlike'):
        send('/me/library', 'PUT' if cmd == 'like' else 'DELETE', uris=value)
        return dict(liked=cmd == 'like')
    raise Problem('Comando inválido.')
