#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset DISPLAY WAYLAND_DISPLAY DESKTOP_STARTUP_ID XDG_ACTIVATION_TOKEN
/usr/bin/python3 -B -m unittest
herdr-app check .
/usr/bin/python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess

with TemporaryDirectory() as folder:
    path = Path(folder)
    for name in ['ui.js', 'mod.json']:
        shutil.copy(name, path)
    src = Path('main.js').read_text().replace('this.panel = props()?.overlay;', 'this.panel = "teste";')
    queue = """
        if (this.page !== "queue") throw Error("Aba inicial");
        this.connected = true;
        this.positions = [1];
        this.queueKey = "teste";
        this.tracks = [{title: "Teste", artist: "Artista", seconds: 100,
                        uri: "spotify:track:AAAAAAAAAAAAAAAAAAAAAA"}];
    """
    remote = """
        Object.assign(this.song, {connected: true, device: "Projetor", duration: 334000, blocked: {skipping_next: true}});
        for (const [action, expected] of [["Next", null], ["Previous", "previous"], ["PlayPause", "pause"],
          ["seek:1000", "seek:333999"], ["+", "volume:70"], ["shuffle", "shuffle:true"], ["repeat", "repeat:context"]])
          if (remoteAction(this.song, action) !== expected) throw Error(action);
        const before = this.song;
        const restart = {...before, position: 1};
        if (!trackChanged(before, {...before, url: "outra"}, "web:control:next") ||
            !trackChanged(before, restart, "web:control:previous") ||
            trackChanged(before, before, "web:control:next") ||
            trackChanged(before, restart, "web:control:next") ||
            trackChanged(before, null, "web:control:previous")) throw Error("Confirmação de faixa");
        this.song.restricted = true;
        if (remoteAction(this.song, "PlayPause")) throw Error("Dispositivo restrito");
    """
    grid = """
        this.page = "pins";
        setShared(gridKey, true);
        setShared(pinsKey, Array.from({length: 12}, (_, i) => ({name: "Playlist " + i, id: String(i)})));
        if (!shared(gridKey)) throw Error("Preferência da grade");
    """
    blocked = """
        this.page = "devices";
        this.connected = this.authorized = true;
        this.localError = "O Spotify não liberou o áudio para o spotifyd nesta conta.";
    """
    for mode in [blocked, grid, remote, 'this.song = {connected: true, active: false};', 'this.page = "queue";', queue, 'this.page = "search";',
                 'this.page = "devices"; this.connected = true;',
                 'this.page = "devices"; this.connected = this.authorized = this.running = true;', 'this.editing = true;', 'this.saving = true;', 'this.page = "pins";']:
        fixture = """
        this.song = { active: true, playing: true, shuffle: false, repeat: "None", seekable: true, volume: 60, title: "Teste",
          position: 84, length: 334, url: "spotify:track:1234567890123456789012" };
        this.received = Date.now();
        """
        test = src.replace('if (checking()) return;', fixture + mode + 'return;')
        (path / 'main.js').write_text(test)
        subprocess.run(['herdr-app', 'check', folder], check=True)
    isolated = src.replace('const pins = () => shared(pinsKey) || [];',
                           'let saved = []; const pins = () => saved;')
    isolated = isolated.replace('setShared(pinsKey, ', 'storePins(')
    isolated += '\nfunction storePins(items) { saved = items; }\n'
    form = """
        this.edit(cx, true);
        const id = "0123456789ABCDEFGHIJKL";
        this.name.set_value("Teste");
        this.link.set_value("spotify:track:" + id);
        this.save(cx);
        if (!this.note || !this.editing || pins().length) throw Error("Aceitou faixa");
        this.link.set_value("https://open.spotify.com/intl-pt/playlist/" + id + "?si=abc");
        this.name.set_value("   ");
        this.save(cx);
        if (!this.editing || pins().length) throw Error("Aceitou nome vazio");
        this.name.set_value(" Teste ");
        this.save(cx);
        if (this.editing || pins()[0].name !== "Teste" || pins()[0].id !== id)
          throw Error("Falha ao fixar playlist");
        this.edit(cx, true);
        this.name.set_value("Outro");
        this.link.set_value("spotify:playlist:" + id);
        this.save(cx);
        if (pins().length !== 1 || pins()[0].name !== "Outro") throw Error("Playlist duplicada");
        return;
    """
    (path / 'main.js').write_text(isolated.replace('if (checking()) return;', form))
    subprocess.run(['herdr-app', 'check', folder], check=True)
PY
