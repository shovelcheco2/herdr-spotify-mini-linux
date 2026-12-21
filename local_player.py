import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from spotify_web import Problem

VERSION = '0.4.2'
ARCHIVES = {
    'x86_64': '6769a83f022fb23f78177f62cb25863741d0d15d5e8be71a5096b3acc022649f',
    'aarch64': '8763b9a18d9ae48ac9285ff1f32cf23552a49758ad7a5a8f5eca444e4745f3a1',
    'armv7l': '7fd475fff355e694b9af3e85d5b98ac59d4d2a566e9e5e88f6184d1935661447',
}
ROOT = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'herdr-spotify-mini'
UNIT = 'herdr-spotify-mini.service'
NAME = 'Spotify Mini · ' + platform.node()
INCOMPATIBLE = 'O Spotify não liberou o áudio para o spotifyd nesta conta.'


def failure():
    return ROOT / ('audio-error-' + VERSION)


def binary():
    return ROOT / ('spotifyd-' + VERSION)


def credentials():
    return ROOT / 'cache/oauth/credentials.json'


def install():
    if binary().is_file():
        return
    arch = platform.machine()
    if arch not in ARCHIVES:
        raise Problem('O player local requer Linux x86_64, aarch64 ou armv7l.')
    target = 'armv7' if arch == 'armv7l' else arch
    url = (f'https://github.com/Spotifyd/spotifyd/releases/download/v{VERSION}/'
           f'spotifyd-linux-{target}-default.tar.gz')
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(dir=ROOT) as folder:
            archive = Path(folder) / 'release.tar.gz'
            with urlopen(url, timeout=30) as response, archive.open('wb') as stream:
                shutil.copyfileobj(response, stream)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVES[arch]:
                raise Problem('O arquivo do spotifyd não passou na verificação.')
            path = Path(folder) / 'spotifyd'
            with tarfile.open(archive, 'r:gz') as release:
                member = release.getmember('spotifyd')
                if not member.isfile():
                    raise Problem('Pacote do spotifyd inválido.')
                with release.extractfile(member) as source, path.open('wb') as output:
                    shutil.copyfileobj(source, output)
            path.chmod(0o700)
            path.replace(binary())
    except (OSError, tarfile.TarError, KeyError):
        raise Problem('Não foi possível instalar o spotifyd pelo GitHub.') from None


def running():
    return bool(shutil.which('systemctl') and subprocess.run(
        ['systemctl', '--user', 'is-active', '--quiet', UNIT], capture_output=True).returncode == 0)


def stop():
    if running() and subprocess.run(['systemctl', '--user', 'stop', UNIT], capture_output=True).returncode:
        raise Problem('Não foi possível parar o player neste PC.')


def forget():
    if ROOT.exists():
        stop()
        credentials().unlink(missing_ok=True)
        failure().unlink(missing_ok=True)


def options():
    return ['--config-path', '/dev/null', '--cache-path', str(ROOT / 'cache')]


def authorize():
    if not shutil.which('systemd-run'):
        raise Problem('O player local requer systemd na sessão do usuário.')
    install()
    (ROOT / 'cache').mkdir(mode=0o700, exist_ok=True)
    try:
        login = subprocess.run([str(binary()), 'authenticate', *options()], umask=0o077,
                               timeout=170, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise Problem('Autorização do spotifyd expirada. Tente novamente.') from None
    if login.returncode or not credentials().is_file():
        raise Problem('Não foi possível autorizar o spotifyd. Confira a conta e a porta 8000.')


def receive():
    command = [str(binary()), *options(), '--no-daemon', '--device-name', NAME, '--device-type', 'computer',
               '--backend', 'pulseaudio', '--no-audio-cache', '--disable-discovery', '--use-mpris=false',
               '--volume-controller', 'soft-volume', '--initial-volume', '50']
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        for line in process.stdout:
            if b'error audio key 0 1' in line or b'audio key error 0 1' in line:
                # O receptor tenta a próxima faixa após a falha, mesmo sem receber áudio.
                process.terminate()
                failure().touch(mode=0o600)
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                return


def start():
    if failure().exists():
        raise Problem(INCOMPATIBLE)
    if running():
        return
    if not credentials().is_file():
        raise Problem('Autorize o spotifyd em Dispositivos antes de tocar.')
    install()
    command = ['systemd-run', '--user', '--quiet', '--collect', '--unit=' + UNIT,
               '--property=Type=exec', '--property=UMask=0077', '--property=StandardOutput=null',
               '--property=StandardError=null', sys.executable, '-B', str(Path(__file__).resolve()), '--receber']
    if subprocess.run(command, capture_output=True).returncode:
        raise Problem('Confira o systemd do usuário e o PulseAudio ou PipeWire.')


def play(send):
    start()
    for delay in (.5, 1, 1, 2, 3, 4, 5):
        time.sleep(delay)
        if not running():
            raise Problem('O spotifyd parou. Confira a saída de áudio e a autorização.')
        for device in send('/me/player/devices').get('devices', []):
            if device.get('name') != NAME or not device.get('id') or device.get('is_restricted'):
                continue
            send('/me/player', 'PUT', {'device_ids': [device['id']], 'play': True})
            for _ in range(12):
                time.sleep(.25)
                if failure().exists():
                    raise Problem(INCOMPATIBLE)
            if not running():
                raise Problem('O player local parou ao tentar reproduzir.')
            return
    raise Problem('Player ainda ausente. Confira se autorizou a mesma conta e atualize Dispositivos.')


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['--receber']:
            receive()
        elif sys.argv[1:] == ['--instalar']:
            install()
            print(binary())
        elif sys.argv[1:] == ['--remover']:
            forget()
            binary().unlink(missing_ok=True)
    except Problem as error:
        sys.exit(str(error))
