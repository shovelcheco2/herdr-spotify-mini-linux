# Spotify Mini for Linux

[![Version](https://img.shields.io/github/v/release/shovelcheco2/herdr-spotify-mini-linux)](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Linux-informational)](#requirements)
[![License](https://img.shields.io/badge/license-Apache--2.0-green)](LICENSE)

[Português](README.md)

An unofficial Linux port of [Spotify Mini](https://github.com/stefanoginella/herdr-powertools/blob/main/docs/spotify-mini.md) from [Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), originally developed by [Stefano Ginella](https://github.com/stefanoginella).

Control Spotify from the bottom bar in Herdr. Connect your account to follow the active Spotify Connect device even when Spotify Desktop is closed. Without an account connection, the mod controls the local app over MPRIS. The interface is in Brazilian Portuguese.

Connect Spotify Premium to [search, manage the queue and switch devices](#optional-queue) inside Herdr.

![Player showing playback progress, volume and two pinned playlists](docs/janela.png)

- Listen on this PC in the background without keeping a browser or Spotify Desktop open
- See the current track, artist, album, cover and playback progress
- Identify tracks and playlists by their covers in the queue, search results, history, library and pinned playlists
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

Tested on Ubuntu 26.04.1 with Herdr 0.1.21, Spotify Desktop, system Python 3, PyGObject and curl. Only MPRIS mode requires Spotify Desktop in the same graphical session as Herdr.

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

In **Fixadas**, choose **Lista** or **Grade**. The grid fits five playlists per row. Hover over a cover to see its full name. Herdr remembers your choice across sessions.

Click **+ Fixar**, enter a name and paste a Spotify playlist URL or URI. Saving the same playlist updates its name. Click the name to play the playlist. Right-click to open it in Spotify or click **−** to unpin it. With an account connected, left-click to play on the active device. In local mode, if Spotify is closed, the click opens the playlist in the app and you may need to start playback there.

In local mode, if Spotify takes focus just after playback starts, the mod minimizes its window so you can return to Herdr. Spotify may appear briefly. This requires Spotify running under X11 or XWayland and libwnck (`gir1.2-wnck-3.0` on Ubuntu). Right-clicks are unaffected.

### Playback and remote control

With your account connected, start playback on your phone, TV or another Spotify Connect player. The panel header shows the active device. The bar, shortcuts and panel follow device changes within a few seconds. Use **Dispositivos** to transfer playback.

Click or drag the progress bar to seek. **Aleatório** toggles shuffle. **Repetir** cycles through repeating the playlist, repeating one track and turning repeat off. Available controls depend on the device. Without an account connection, the mod uses the local client’s controls.

### Listen on this PC

**Account compatibility.** Spotify prevents playback through librespot on some accounts, even with Premium. When the [documented audio error](https://github.com/librespot-org/librespot/issues/1649) occurs, the Mini stops the receiver to prevent repeated skips. Remote control of other devices remains available.

1. [Connect a Premium account](#optional-queue) and open **Dispositivos → Autorizar este PC**.
2. On first use, the Mini downloads [spotifyd 0.4.2](https://github.com/Spotifyd/spotifyd/releases/tag/v0.4.2) and verifies the archive before installation. Authorize spotifyd in the browser with the same account you use in Herdr. Review the requested permissions. Close the tab after confirmation.
3. Click **Tocar neste PC**. The Mini starts the receiver in the background and requests a transfer. If nothing is playing, select a track or playlist in Herdr.

The receiver appears on Spotify Connect as **Spotify Mini · computer name**. Closing the panel keeps playback running. **Encerrar** stops the receiver and retains authorization. **Desvincular PC** also removes the local spotifyd credential. To revoke access at Spotify, use [Account apps](https://www.spotify.com/account/apps/).

[Spotifyd](https://github.com/Spotifyd/spotifyd) is an unofficial client based on [librespot](https://github.com/librespot-org/librespot). The librespot project warns that this use may conflict with Spotify’s terms. Optional playback on this PC requires a systemd user session and PulseAudio or PipeWire with PulseAudio compatibility. Packages are available for Linux x86_64, aarch64 and armv7l. Port 8000 on 127.0.0.1 must be available during login.

Run `./instalar.sh --player` to download the receiver during installation. The standard installation downloads it only when you select **Autorizar este PC**. No service is enabled at boot.

### Account features

| Where | What you can do |
| --- | --- |
| Dispositivos | See the active device and transfer playback with Spotify Connect |
| Buscar | Find tracks by title or artist and view up to 10 results |
| Histórico | Browse up to 50 recently played tracks |
| Biblioteca | Load account playlists automatically, 50 per page, and choose **+ Fixar** to keep one in the local panel |
| Heart | Check, like or unlike the current track |
| **+** button | Add a track from search, history or the queue to the end of the active device's queue |

**Fixadas** keeps local names and links. **Biblioteca** loads your Spotify playlists when you open the tab. Pinning and unpinning only change local data. Use **Buscar** for in-panel search or **Buscar no Spotify** to open the app.

| Devices | Library |
| --- | --- |
| ![Spotify Connect with an active laptop and a phone transfer option](docs/dispositivos.png) | ![Account playlists with pin controls](docs/biblioteca.png) |

| In-panel search | Active device queue |
| --- | --- |
| ![Results with artists, durations and queue buttons](docs/busca.png) | ![Upcoming songs and refresh button](docs/fila.png) |

### Optional queue

The panel opens on **Fila** when your account is connected and on **Fixadas** otherwise.

Account features require Spotify Premium, a browser, a Secret Service keyring and the libsecret Python bindings (`gir1.2-secret-1` on Ubuntu). Each user sets up their own [personal app](https://developer.spotify.com/personal/documentation/web-api/concepts/access-tiers).

1. Open the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and create an app for the Web API.
2. Add `http://127.0.0.1:43821/callback` exactly as written under **Redirect URIs** and save.
3. Copy the **Client ID**. Keep the **Client Secret** private. The mod only needs the ID.
4. In Herdr, open **Spotify Mini → Conta**, paste the ID and click **Conectar**. Approve in the browser and return to Herdr within three minutes.

If you connected on 0.2.0, use **Conta → Desconectar** and sign in again to grant the new permissions.

Start playback on the device you want to use. The queue loads when you open the tab, click **Atualizar** or select a track. If you connected on 0.3.0, your existing authorization still works.

**In Fila, click a track to skip to its position in the queue.** When the sequence matches the album or playlist, the Mini jumps directly to that position. Otherwise, including when shuffle is on, it mutes the device, skips through the queue and restores the volume. This can take a few seconds. If the device cannot confirm it is muted, the Mini cancels the jump. Selecting the next track needs no volume change.

In **Buscar** and **Histórico**, clicking a track plays it on its own and can replace the current sequence. Use **+** to add it to the queue. Episodes, local files and unavailable items are view-only.

To remove the stored authorization from your computer, choose **Conta → Desconectar** before uninstalling. To revoke access on Spotify, open [Account apps](https://www.spotify.com/account/apps/). Reconnect if authorization expires.

### Spotify shortcuts

**Músicas curtidas** opens Liked Songs. To see your playlists, focus Spotify and press **Alt + Shift + 1**. See [Spotify keyboard shortcuts](https://support.spotify.com/us/article/keyboard-shortcuts/).

### Limitations

Without a connected account, use the heart menu to open the current track in Spotify. Search and Liked Songs links depend on the client's URI support.

## Data

With an account connected, the mod periodically checks playback through the Web API while enabled, even when the panel is closed. Without an account, it reads playback information over the session bus. The panel loads artwork from Spotify servers. With an account connected, opening Fixadas may fetch each pinned playlist’s cover by ID. Herdr’s `data/spotify-mini` directory caches up to eight covers in `art` and 100 thumbnails in `thumbs`. Playlist names and IDs are stored in `shared.json` without sharing parameters. Local controls require no tokens.

OAuth with PKCE requests the following [Spotify permissions](https://developer.spotify.com/personal/documentation/web-api/concepts/scopes)

- `user-read-playback-state`, `user-modify-playback-state`
- `user-library-read`, `user-library-modify`
- `playlist-read-private`, `playlist-read-collaborative`
- `user-read-recently-played`

The Web API Client ID and tokens are stored in the Linux keyring. Queue contents stay in memory. Herdr saves the list or grid preference in `shared.json`.

The spotifyd executable and credential live in `~/.local/share/herdr-spotify-mini` or `$XDG_DATA_HOME/herdr-spotify-mini`. The credential is stored in `cache/oauth/credentials.json` with access restricted to your user. The Mini disables local network discovery and audio caching. Disconnecting the account or uninstalling the mod also stops the receiver and removes its local credential. The spotifyd project distributes the executable separately under GPL-3.0.

## Development

Run `./testar.sh` to validate the mod without installing it. Checks run without opening windows in the dock. Inspect playback with `/usr/bin/python3 player.py bar`. After changes, run `./instalar.sh` and check `herdr-app status`.

### Brief gear icon in the GNOME dock

Running `herdr-app check .` directly can briefly show a gear labeled **Unknown** in the dock. Running several checks in a row can make it flash repeatedly.

Since [0.3.0](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/tag/v0.3.0), `./testar.sh` and `./instalar.sh` run these checks without a graphical display. For a single check, run

```bash
env -u DISPLAY -u WAYLAND_DISPLAY -u DESKTOP_STARTUP_ID -u XDG_ACTIVATION_TOKEN herdr-app check .
```

## Credits

Developed with assistance from AI tools.

The interface and features follow Stefano Ginella's [Spotify Mini](https://github.com/stefanoginella/herdr-powertools), licensed under [Apache 2.0](https://github.com/stefanoginella/herdr-powertools/blob/main/LICENSE). The Linux integration uses MPRIS and PyGObject. Controls and icons were implemented for this version. See [NOTICE](NOTICE).

Screenshots show Herdr running the mod with fictional MPRIS and Web API data and the built-in record icon. No third-party artwork or audio was used.

Spotify is a trademark of Spotify AB. This project is independent of Spotify and Herdr Power Tools.

## License

[Apache 2.0](LICENSE)
