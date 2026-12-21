#!/usr/bin/env bash
set -euo pipefail

if [[ -z ${BASH_SOURCE[0]:-} ]]; then
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL https://github.com/shovelcheco2/herdr-spotify-mini-linux/archive/refs/heads/main.tar.gz |
        tar -xz -C "$tmp" --strip-components=1
    cd "$tmp"
else
    cd "$(dirname "${BASH_SOURCE[0]}")"
fi
base="${HERDR_APP_HOME:-$HOME/.config/herdr-app}"
dest="$base/mods/spotify-mini"
test -d "$base/mods" || { echo "Abra o Herdr antes de instalar."; exit 1; }

if [[ ${1:-} == --remover ]]; then
    /usr/bin/python3 -B local_player.py --remover
    /usr/bin/python3 atalhos.py "$base/keys.json" --remover
    if [[ -d "$dest" ]]; then
        mkdir -p "$base/data/spotify-mini"
        mv "$dest" "$base/data/spotify-mini/backup-$(date +%s)"
    fi
    exit 0
fi

/usr/bin/python3 -c 'from gi.repository import Gio'
env -u DISPLAY -u WAYLAND_DISPLAY -u DESKTOP_STARTUP_ID -u XDG_ACTIVATION_TOKEN herdr-app check .
mkdir -p "$dest/icons"
cp icons/*.svg "$dest/icons/"
cp player.py spotify_web.py local_player.py ui.js LICENSE NOTICE "$dest/"
if [[ -f "$dest/player.html" ]] && grep -q 'onSpotifyWebPlaybackSDKReady' "$dest/player.html"; then
    unlink "$dest/player.html"
fi
if [[ ${1:-} == --player ]]; then
    /usr/bin/python3 -B local_player.py --instalar
fi
cp mod.json main.js "$dest/"
/usr/bin/python3 atalhos.py "$base/keys.json"
echo "Spotify Mini instalado. Adicione o bloco spotify-mini ao layout do Herdr se a barra não aparecer."
