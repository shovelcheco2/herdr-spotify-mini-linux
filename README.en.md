# Spotify Mini for Linux

[![Version](https://img.shields.io/github/v/release/shovelcheco2/herdr-spotify-mini-linux)](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Linux-informational)](#requirements)
[![License](https://img.shields.io/badge/license-Apache--2.0-green)](LICENSE)

[Português](README.md)

An unofficial Linux port of [Spotify Mini](https://github.com/stefanoginella/herdr-powertools/blob/main/docs/spotify-mini.md) from [Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), originally developed by [Stefano Ginella](https://github.com/stefanoginella).

Control Spotify Desktop from the bottom bar in Herdr. The original runs on macOS. This independent implementation uses MPRIS over D-Bus on Linux. The interface is in Brazilian Portuguese.

![Player showing playback progress, volume and two pinned playlists](docs/janela.png)

- See the current track, artist, album, cover and playback progress
- Pause playback, skip tracks and adjust volume
- Pin playlists under custom names
- Hide track names in the bar while sharing your screen

| Playing | Paused |
| --- | --- |
| ![Bar with pause button](docs/barra.png) | ![Bar with play button](docs/pausa.png) |

## Installation

Open Herdr at least once, then run

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/herdr-spotify-mini-linux/main/instalar.sh | bash
```

For a specific version, download and extract the source archive from [Releases](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases) and run `./instalar.sh` inside it. The installer uses `~/.config/herdr-app/mods/spotify-mini` or your custom `HERDR_APP_HOME` and adds available shortcuts to `keys.json`. No sudo required.

If the bar is missing, add a 32 px `spotify-mini` block at the bottom of your personal Herdr layout.

Run `./instalar.sh --remover` to uninstall. This backs up the mod under `data/spotify-mini` and keeps pinned playlists. Remove the layout block to reclaim its space.

### Requirements

Tested on Ubuntu 26.04.1 with Herdr 0.1.21, Spotify Desktop, system Python 3, PyGObject and curl. Run Herdr and Spotify in the same graphical session. Playback control stays local even in remote spaces.

## Usage

Click the equalizer or track title to open the panel. Search for Spotify Mini in the Herdr command palette to hide track names or disable controls. Disabling the mod leaves playback running and keeps the space reserved in the layout.

| Action | Herdr | Panel |
| --- | --- | --- |
| Toggle panel | Ctrl + Alt + Shift + M | Esc closes |
| Play or pause | Ctrl + Alt + Shift + P | Space |
| Previous or next | Ctrl + Alt + Shift + ← or → | ← or → |
| Volume in 10-point steps | Ctrl + Alt + Shift + ↓ or ↑ | ↓ or ↑ |
| Show save options | Ctrl + Alt + Shift + L | L |

### Playlists

Click **+ Fixar**, enter a name and paste a Spotify playlist URL or URI. Saving the same playlist updates its name. Click the name to play the playlist. Right-click to open it in Spotify or click **−** to unpin it. If Spotify is closed, the click opens the playlist in the app and you may need to start playback there.

If Spotify takes focus just after playback starts, the mod minimizes its window so you can return to Herdr. Spotify may appear briefly. This requires Spotify running under X11 or XWayland and libwnck (`gir1.2-wnck-3.0` on Ubuntu). Right-clicks are unaffected.

### Spotify shortcuts

**Músicas curtidas** opens Liked Songs. To see your playlists, focus Spotify and press **Alt + Shift + 1**. See [Spotify keyboard shortcuts](https://support.spotify.com/us/article/keyboard-shortcuts/).

### Limitations

MPRIS does not expose liked status. Use the heart menu to open a track and save it in Spotify. Search and Liked Songs links depend on the client's URI support.

## Data

The mod reads playback information over the session bus. Opening the panel may fetch artwork from `i.scdn.co`. The eight most recent covers are cached under `data/spotify-mini/art` in the Herdr directory. Playlist names and IDs are stored in `shared.json` without sharing parameters. No password or token is required.

## Development

Run `herdr-app check .` without installing, then `./testar.sh` for tests. Inspect playback with `/usr/bin/python3 player.py bar`. After changes, run `./instalar.sh` and check `herdr-app status`.

## Credits

Developed with assistance from AI tools.

The interface and features follow Stefano Ginella's [Spotify Mini](https://github.com/stefanoginella/herdr-powertools), licensed under [Apache 2.0](https://github.com/stefanoginella/herdr-powertools/blob/main/LICENSE). The Linux integration uses MPRIS and PyGObject. Controls and icons were implemented for this version. See [NOTICE](NOTICE).

Screenshots show Herdr running the mod with fictional MPRIS data and the built-in record icon. No third-party artwork or audio was used.

Spotify is a trademark of Spotify AB. This project is independent of Spotify and Herdr Power Tools.

## License

[Apache 2.0](LICENSE)
