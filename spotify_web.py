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
SCOPES = 'user-read-playback-state user-modify-playback-state'
TOKEN = 'https://accounts.spotify.com/api/token'
PLAYER = 'https://api.spotify.com/v1/me/player'
TRACK = re.compile(r'spotify:track:[a-zA-Z0-9]{22}')


class Problem(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(request):
    with build_opener(NoRedirect).open(request, timeout=10) as response:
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


def api(vault, session, uri=None):
    for attempt in range(2):
        if attempt or session['expires'] <= time.time():
            session = exchange(session['client'], grant_type='refresh_token', refresh_token=session['refresh'])
            vault.write(session)
        headers = {'Authorization': 'Bearer ' + session['access']}
        if uri:
            headers['Content-Type'] = 'application/json'
            request = Request(PLAYER + '/play', json.dumps({'uris': [uri]}).encode(), headers, method='PUT')
        else:
            request = Request(PLAYER + '/queue', headers=headers)
        try:
            return fetch(request)
        except HTTPError as error:
            if error.code != 401 or attempt:
                raise


def items(data):
    result = []
    for entry in data.get('queue') or []:
        if not entry:
            continue
        artists = ', '.join(a['name'] for a in entry.get('artists') or [])
        uri = entry.get('uri') or ''
        playable = TRACK.fullmatch(uri) and entry.get('is_playable') is not False and not entry.get('is_local')
        result.append(dict(title=entry.get('name') or 'Sem título', artist=artists or 'Spotify',
                           seconds=(entry.get('duration_ms') or 0) // 1000, uri=uri if playable else ''))
    return result


def run(action):
    connected = False
    try:
        vault = Vault()
        if action == 'disconnect':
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
        if action.startswith('select:'):
            uri = action.removeprefix('select:')
            if not TRACK.fullmatch(uri):
                raise Problem('Faixa inválida.')
            api(vault, session, uri)
            return dict(connected=True, played=True)
        return dict(connected=True, items=items(api(vault, session)))
    except HTTPError as error:
        message = {401: 'Acesso expirado. Desconecte e reconecte.',
                   403: 'Confira o Premium e o acesso do app no Spotify.',
                   404: 'Inicie a reprodução em um dispositivo Spotify.',
                   429: 'Limite do Spotify atingido. Tente mais tarde.'}.get(error.code, 'Spotify indisponível.')
    except Problem as error:
        message = str(error)
    except GLib.Error:
        message = 'Confira o cofre de senhas e o navegador da sessão.'
    except (OSError, ValueError, KeyError, TypeError):
        message = 'Falha ao consultar o Spotify. Verifique a conexão.'
    return dict(connected=connected or action == 'disconnect', error=message)
