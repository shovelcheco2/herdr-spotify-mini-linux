import fcntl
import json
import re
import secrets
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.error import HTTPError

from gi.repository import Gio, GLib

from spotify_web import Loopback, Problem, Vault, api, exchange


class PlaybackHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        page = isinstance(data, bytes)
        body = data if page else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', ('text/html' if page else 'application/json') + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if page:
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
                             "style-src 'unsafe-inline'; script-src 'nonce-" + self.server.nonce +
                             "' https://sdk.scdn.co; frame-src https://sdk.scdn.co; "
                             "connect-src 'self' https://*.spotify.com wss://*.spotify.com; "
                             "img-src https://i.scdn.co")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host or self.path != '/':
            return self.reply(404, {})
        self.reply(200, self.server.page)

    def do_POST(self):
        server = self.server
        if (self.headers.get('Host') != server.host or self.headers.get('Origin') != 'http://' + server.host
                or not secrets.compare_digest(self.headers.get('Authorization', '').encode(), server.auth)):
            return self.reply(403, {})
        if self.path == '/start' and server.key:
            key = secrets.token_urlsafe(32)
            server.key = None
            server.auth = ('Bearer ' + key).encode()
            return self.reply(200, {'key': key})
        if server.key:
            return self.reply(403, {})
        if self.path == '/end':
            server.deadline = 0
            return self.reply(200, {})
        try:
            session = server.vault.read()
            if not session or session.get('local') != server.identity:
                server.deadline = 0
                return self.reply(401, {})
            server.deadline = time.monotonic() + 180
            if self.path == '/ping':
                return self.reply(200, {})
            if self.path == '/token':
                if session['expires'] <= time.time() + 30:
                    session.update(exchange(session['client'], grant_type='refresh_token',
                                            refresh_token=session['refresh']))
                    server.vault.write(session)
                return self.reply(200, {'access': session['access']})
            if self.path == '/transfer':
                device = self.headers.get('X-Device', '')
                if not re.fullmatch('[A-Za-z0-9._:-]{1,256}', device):
                    return self.reply(400, {})
                api(server.vault, session, '/me/player', 'PUT', {'device_ids': [device], 'play': True})
                return self.reply(200, {})
            self.reply(404, {})
        except HTTPError as error:
            self.reply(error.code, {})
        except (OSError, GLib.Error, Problem, ValueError, KeyError):
            self.reply(503, {})


class PlaybackServer(Loopback):
    def __init__(self, vault, identity):
        super().__init__(('127.0.0.1', 0), PlaybackHandler)
        self.vault = vault
        self.identity = identity
        self.host = '127.0.0.1:' + str(self.server_port)
        self.nonce = secrets.token_urlsafe(24)
        self.key = secrets.token_urlsafe(32)
        self.auth = ('Bearer ' + self.key).encode()
        self.page = Path(__file__).with_name('player.html').read_bytes().replace(b'__NONCE__', self.nonce.encode())
        self.timeout = 1
        self.deadline = time.monotonic() + 180


def launch():
    process = subprocess.Popen([sys.executable, '-B', __file__], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    with process.stdout:
        status = process.stdout.readline().strip()
    if status == b'active':
        return 'O player já está aberto. Use a aba Spotify Mini ou transfira em Dispositivos.'
    if status != b'open':
        raise Problem('Não foi possível abrir o player no navegador.')
    return 'Clique em Tocar neste PC na aba Spotify Mini e mantenha a aba aberta.'


def serve():
    with open(__file__, 'rb') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('active', flush=True)
            return
        vault = Vault()
        identity = (vault.read() or {}).get('local')
        if not identity:
            return
        with PlaybackServer(vault, identity) as server:
            Gio.AppInfo.launch_default_for_uri('http://' + server.host + '/#' + server.key, None)
            print('open', flush=True)
            while time.monotonic() < server.deadline:
                server.handle_request()


if __name__ == '__main__':
    serve()
