import { View, div, image } from "gpui-kit";
import { Input, InputState, SliderState, v_flex } from "gpui-base";
import { appHome, checking, closeOverlay, exec, nextCommand, notify, openOverlay, props, run,
  setShared, shared, theme, window } from "herdr";
import { button, clock, green, icon, Marquee, meter, muted, row, slider, white } from "./ui.js";

const gridKey = "spotify-mini.grid";
const pinsKey = "spotify-mini.playlists";
const hiddenKey = "spotify-mini.hidden";
const offKey = "spotify-mini.disabled";
const panelKey = "spotify-mini.panel";
const commands = { play: "PlayPause", anterior: "Previous", proxima: "Next", mais: "+", menos: "-" };
const shortcuts = { space: "play", left: "anterior", right: "proxima", up: "mais", down: "menos", l: "salvar" };
const pins = () => shared(pinsKey) || [];
const itemUri = url => {
  const match = (url || "").match(/(track|episode)[/:]([a-zA-Z0-9]{22})/);
  return match ? "spotify:" + match[1] + ":" + match[2] : "";
};

const retryKey = "spotify-mini.retry";

function remoteAction(s, action) {
  if (s.restricted) return null;
  const blocked = s.blocked || {};
  if (action === "PlayPause") {
    if (blocked[s.playing ? "pausing" : "resuming"]) return null;
    return s.playing ? "pause" : "play";
  }
  if (action === "Previous") return blocked.skipping_prev ? null : "previous";
  if (action === "Next") return blocked.skipping_next ? null : "next";
  if (action === "shuffle" && s.shuffle != null) return "shuffle:" + !s.shuffle;
  if (action === "repeat" && s.repeat) {
    if (s.repeat === "None" && !blocked.toggling_repeat_context) return "repeat:context";
    if (s.repeat !== "Track" && !blocked.toggling_repeat_track) return "repeat:track";
    return "repeat:off";
  }
  if (action.startsWith("seek:") && s.seekable)
    return "seek:" + Math.min(s.duration - 1, Math.round(Number(action.slice(5)) * s.duration / 1000));
  if (s.volume != null) {
    if (action.startsWith("volume:")) return action;
    if (action === "+" || action === "-")
      return "volume:" + Math.max(0, Math.min(100, s.volume + (action === "+" ? 10 : -10)));
  }
  return null;
}

function trackChanged(before, after, action) {
  if (!after?.url || !before.url || after.device !== before.device) return false;
  return after.url !== before.url ||
    (action === "web:control:previous" && before.position > 5 && after.position <= 3);
}

async function request(action) {
  if ((action === "bar" || action.startsWith("web:")) && !["web:disconnect", "web:account"].includes(action)
      && shared(retryKey) > Date.now())
    return { connected: true, error: "Limite do Spotify atingido. Tente mais tarde." };
  const r = await exec("/usr/bin/python3", ["-B", appHome() + "/mods/spotify-mini/player.py", action], { on: null, timeout: /^web:(connect:|advance:|local(-auth)?$)/.test(action) ? 220000 : 30000 });
  if (r.code) throw Error(r.stderr);
  const result = JSON.parse(r.stdout);
  if (result.retry) setShared(retryKey, Date.now() + result.retry * 1000);
  if (action === "web:disconnect") setShared(retryKey, null);
  return result;
}

export default class SpotifyMini extends View {
  init(_props, cx) {
    this.panel = props()?.overlay;
    this.song = {};
    this.note = "";
    this.title = new Marquee("title");
    this.artist = new Marquee("artist");
    if (this.panel) {
      this.focus = cx.focus_handle();
      this.focus.focus();
      this.thumbs = new Map();
      this.pinArt = new Map();
      this.openSave = props()?.save;
      this.page = this.openSave ? "pins" : "queue";
      this.tracks = [];
      this.query = InputState.new({ placeholder: "Música ou artista" });
      this.query.on("submit", (_, cx) => this.search(cx));
      this.progress = SliderState.new({max: 1000, value: 0});
      this.progress.on("change", (_, cx) => {
        if (!this.seekTrack) this.seekTrack = this.song.url;
        cx.notify();
      });
      this.progress.on("release", (value, cx) => {
        const url = this.seekTrack;
        this.seekTrack = null;
        if (this.song.seekable && (!url || url === this.song.url)) this.send(cx, "seek:" + Math.round(value));
      });
      this.client = InputState.new({ placeholder: "Client ID do Spotify" });
      this.client.on("submit", (_, cx) => this.connect(cx));
      this.name = InputState.new({ placeholder: "Nome da playlist" });
      this.link = InputState.new({ placeholder: "Link ou URI do Spotify" });
      this.link.on("submit", (_, cx) => this.save(cx));
      this.volume = SliderState.new({ value: 0 });
      this.volume.on("change", (_, cx) => { this.dragging = true; cx.notify(); });
      this.volume.on("release", (value, cx) => {
        this.dragging = false;
        this.send(cx, "volume:" + Math.round(value));
      });
    }
    if (checking()) return;
    if (!this.panel) {
      setShared(panelKey, null);
      cx.spawn(async cx => {
        for (;;) this.command(cx, await nextCommand());
      });
    } else {
      setShared(panelKey, this.panel);
      if (!this.openSave) this.web(cx, "queue", true);
      cx.timer.every(1000, cx => {
        if (this.song.playing && window()?.visible) {
          this.tick();
          cx.notify();
        }
      });
    }
    this.watch(cx);
  }

  async close() {
    this.pendingPlay = null;
    if (this.panel && shared(panelKey) === this.panel) setShared(panelKey, null);
  }

  watch(cx) {
    if (this.watching || shared(offKey)) return;
    this.watching = true;
    cx.spawn(async cx => {
      let wait = false;
      while (!shared(offKey)) {
        try {
          const rev = this.revision;
          const song = await request(wait ? "wait" : "bar");
          if (rev === this.revision && !shared(offKey)) this.update(cx, song);
          wait = !this.song.connected;
          if (!wait) {
            const delay = this.failed ? 30000 : this.song.playing ? (this.panel ? 4000 : 7000) : 12000;
            await cx.sleep(Math.max(delay, (shared(retryKey) || 0) - Date.now()));
          }
        } catch {
          this.failed = true;
          cx.notify();
          await cx.sleep(5000);
          wait = false;
        }
      }
      this.watching = false;
    });
  }

  update(cx, song) {
    const changed = this.song.url && song.url && this.song.url !== song.url;
    this.song = song;
    this.failed = !!song.error;
    this.received = Date.now();
    if (this.panel) {
      this.tick();
      if (changed && this.page === "queue" && !this.loading && !this.saving && this.connected)
        this.web(cx, "queue");
      if (this.openSave) {
        this.openSave = false;
        this.favorite(cx);
      }
      if (!this.dragging && song.volume != null && song.volume !== this.volume.value())
        this.volume.set_value(song.volume);
      if (song.art !== this.artUrl) {
        this.artUrl = song.art;
        this.cover = "";
        if (song.art) cx.spawn(async cx => {
          try {
            const path = await request("art:" + song.art);
            if (song.art === this.artUrl) this.cover = path;
            cx.notify();
          } catch {}
        });
      }
    }
    cx.notify();
  }

  send(cx, action) {
    this.note = "";
    const link = action.startsWith("spotify:") || action === "setup";
    if (!link && !this.received) return;
    if (!link && this.song.connected) {
      if (action.startsWith("play:playlist:")) action = "web:" + action.slice(5);
      else {
        const control = remoteAction(this.song, action);
        if (!control) return;
        action = "web:control:" + control;
      }
    }
    const play = action.startsWith("play:") && this.song.active && window()?.active;
    const token = play ? {} : null;
    this.pendingPlay = token;
    const before = this.song;
    cx.spawn(async cx => {
      let result;
      try {
        result = await request(action);
      } catch {
        result = { error: "O Spotify não respondeu ao comando." };
      }
      if (result.uncertain) {
        const song = await this.refresh(cx, 900);
        if (trackChanged(before, song, action)) return;
      }
      if (result.error) {
        notify({ title: "Spotify Mini", body: result.error, level: "error" });
        return;
      }
      if (play) this.keepFocus(cx, token);
      if (!link) await this.refresh(cx, action.startsWith("web:") ? 650 : 200);
    });
  }

  async refresh(cx, delay) {
    const revision = (this.revision || 0) + 1;
    this.revision = revision;
    await cx.sleep(delay);
    if (revision !== this.revision || shared(offKey)) return;
    try {
      if (this.panel && (this.song.connected || this.loading === "connect")) run("spotify-mini.atualizar");
      const song = await request("bar");
      if (revision === this.revision && !shared(offKey) && !song.error) {
        this.revision++;
        this.update(cx, song);
        return song;
      }
    } catch {
      // A consulta periódica recupera o estado sem repetir o comando.
    }
  }

  keepFocus(cx, token) {
    cx.spawn(async cx => {
      for (let i = 0; i < 25 && this.pendingPlay === token; i++) {
        if (!window()?.active) {
          try {
            await request("minimize-spotify");
          } catch {}
          return;
        }
        await cx.sleep(50);
      }
    });
  }

  command(cx, cmd) {
    const panel = shared(panelKey);
    if (cmd === "ativar") {
      setShared(offKey, !shared(offKey));
      if (shared(offKey)) {
        this.revision = (this.revision || 0) + 1;
        if (panel) closeOverlay(panel);
        this.song = {};
      } else this.watch(cx);
    } else if (cmd === "atualizar") {
      if (!shared(offKey)) cx.spawn(async cx => this.refresh(cx, 0));
    } else if (shared(offKey)) {
      notify({ title: "Spotify Mini", body: "Use Ativar ou desativar na paleta de comandos." });
    } else if (cmd === "nomes") {
      setShared(hiddenKey, !shared(hiddenKey));
    } else if (cmd === "abrir" && panel) {
      closeOverlay(panel);
    } else if (cmd === "salvar" && this.panel) {
      if (!this.loading) this.favorite(cx);
    } else if (cmd === "abrir" || cmd === "salvar") {
      if (panel) closeOverlay(panel);
      openOverlay({ mod: "spotify-mini", kind: "dialog", width: 450, height: 554, props: { save: cmd === "salvar" } });
    } else if (commands[cmd] && this.song.active && this.loading !== "advance") {
      this.send(cx, commands[cmd]);
    }
    cx.notify();
  }

  edit(cx, editing) {
    this.editing = editing;
    this.saving = false;
    this.note = "";
    if (editing) {
      this.name.set_value("");
      this.link.set_value("");
      this.name.focus();
    } else this.focus.focus();
    cx.notify();
  }

  save(cx) {
    const name = this.name.value().trim();
    const match = this.link.value().trim().match(/^(?:spotify:playlist:|https:\/\/open\.spotify\.com\/(?:intl-[\w-]+\/)?playlist\/)([a-zA-Z0-9]{22})\/?(?:[?#].*)?$/);
    if (!match || !name) {
      this.note = "Informe o nome e um link de playlist válido.";
      cx.notify();
      return;
    }
    const id = match[1];
    setShared(pinsKey, [{ id, name }, ...pins().filter(p => p.id !== id)]);
    this.edit(cx, false);
    if (this.connected && !checking()) this.loadPins(cx);
  }

  controls(compact) {
    const { playing, url } = this.song;
    const control = (cmd, asset, hint) => {
      const main = cmd === "play" && !compact;
      if (cmd !== "salvar" && this.song.connected && !remoteAction(this.song, commands[cmd]))
        return row().justify_center().size(compact ? 28 : main ? 44 : 33).text_color("#64716a").child(icon(asset, main ? 20 : 15));
      const b = button(cmd, icon(asset, main ? 20 : 15), cx => this.command(cx, cmd), hint)
        .size(compact ? 28 : main ? 44 : 33);
      if (cmd === "salvar") b.on_mouse_down("right", (_, cx) => this.command(cx, cmd));
      return main ? b.rounded(22).bg(green).text_color("#0b1911").hover(el => el.bg("#47e780")) : b;
    };
    const group = row().gap(compact ? 2 : 5)
      .child(control("anterior", "previous", "Anterior"))
      .child(control("play", playing ? "pause" : "play", playing ? "Pausar" : "Reproduzir"))
      .child(control("proxima", "next", "Próxima"));
    if (itemUri(url)) group.child(control("salvar", "heart", "Salvar no Spotify"));
    return group;
  }

  bar() {
    const s = this.song;
    const bar = row().size_full().bg(theme().chrome).justify_center().text_color(white).text_size(13);
    if (shared(offKey)) return bar;
    const label = shared(hiddenKey) ? "Spotify" : [s.title, s.artist].filter(Boolean).join(" · ") || "Spotify";
    const item = row().rounded(7).bg("#101114").h(28).px(7).gap(6);
    const area = row().gap(7).child(meter(s.playing));
    if (s.title) area.child(this.title.render(label, 192, 13));
    item.child(button("abrir", area, cx => this.command(cx, "abrir"), this.failed ? "Erro ao consultar Spotify" : label).h(28));
    if (s.title) item.child(this.controls(true));
    return bar.child(item);
  }

  tick() {
    const s = this.song;
    if (this.seekTrack || !s.length) return;
    const elapsed = (s.position || 0) + (s.playing ? (Date.now() - this.received) / 1000 : 0);
    this.progress.set_value(Math.min(1000, Math.round(1000 * elapsed / s.length)));
  }

  details() {
    const s = this.song;
    const elapsed = (s.position || 0) + (s.playing ? Math.floor((Date.now() - this.received) / 1000) : 0);
    const pos = this.seekTrack ? Math.round(this.progress.value() * s.length / 1000) : Math.min(elapsed, s.length || elapsed);
    const art = div().size(86).rounded(5).overflow_hidden().bg("#0b1712")
      .child(this.cover ? image(this.cover).size(86) : icon("disc", 86).text_color("#456358"));
    const hint = s.error || (!this.received ? "Consultando reprodução…" : s.active ? "Escolha uma faixa" :
      s.connected ? "Inicie a reprodução em um aparelho" : "Abra o Spotify para começar");
    const info = v_flex().gap(6)
      .child(this.title.render(s.title || "Spotify", 310, 22))
      .child(this.artist.render(s.artist || hint, 310, 15).text_color("#d1e7db"))
      .child(div().w(310).truncate().text_color(muted).child(s.album || ""));
    const progress = s.seekable && s.length ? slider(this.progress) : div().flex_1().h(3).rounded(2).bg("#445c4d")
      .child(div().h(3).rounded(2).bg("#b7e8c8").w((s.length ? pos / s.length * 100 : 0) + "%"));
    return v_flex().bg("#1b3328").px(18).py(9).gap(6)
      .child(row().gap(16).child(art).child(info))
      .child(row().gap(8).text_size(11).child(clock(pos)).child(progress).child(clock(s.length || 0)));
  }

  transport() {
    const bar = row().h(61).px(18).gap(13).bg("#101b17").flex_shrink_0();
    if (!this.received) return bar;
    if (!this.song.active && this.song.connected)
      return bar.child(button("choose", "Escolher dispositivo", cx => this.openPage(cx, "devices")).text_color(green).p(6));
    if (!this.song.active) return bar.child(button("start", "Abrir Spotify ↗", cx => this.send(cx, "spotify:search")).text_color(green).p(6));
    bar.child(this.controls(false));
    if (this.song.volume != null && this.loading !== "advance") bar.child(row().flex_1().gap(12).text_color(muted)
      .child("Volume").child(slider(this.volume)).child(div().w(36).child(Math.round(this.volume.value()) + "%")));
    return bar;
  }

  thumbnail(url, playlist = false, size = 32) {
    const path = this.thumbs.get(url);
    return row().size(size).flex_shrink_0().justify_center().rounded(4).overflow_hidden().bg("#35433c")
      .child(path ? image(path).size(size) : icon(playlist ? "list" : "disc", 18).text_color(muted));
  }

  async loadArt(cx, tracks, page) {
    const urls = [...new Set(tracks.map(item => item.art).filter(url => url && !this.thumbs.has(url)))];
    for (let i = 0; i < urls.length && this.page === page && this.tracks === tracks; i += 6) {
      try {
        const paths = await request("thumbs:" + JSON.stringify(urls.slice(i, i + 6)));
        if (this.tracks !== tracks) return;
        for (const [url, path] of Object.entries(paths)) if (path) this.thumbs.set(url, path);
        cx.notify();
      } catch {}
    }
  }

  loadPins(cx) {
    const tracks = this.tracks;
    cx.spawn(async cx => {
      for (const {id} of pins()) {
        if (this.page !== "pins" || this.tracks !== tracks) return;
        try {
          if (!this.pinArt.has(id)) {
            const result = await request("web:pin-art:" + id);
            if (!result.connected || result.retry) return;
            if (result.error) continue;
            this.pinArt.set(id, result.art);
          }
          if (this.tracks !== tracks) return;
          const url = this.pinArt.get(id);
          if (url && !this.thumbs.has(url)) {
            const paths = await request("thumbs:" + JSON.stringify([url]));
            if (paths[url]) this.thumbs.set(url, paths[url]);
          }
          cx.notify();
        } catch {}
      }
    });
  }

  openPage(cx, page) {
    if (this.loading) return;
    this.page = page;
    this.thumbs.clear();
    this.editing = false;
    this.saving = false;
    this.tracks = [];
    this.webError = this.message = "";
    this.offset = 0;
    this.focus.focus();
    if (page === "search") {
      this.query.focus();
    } else if (page === "library") {
      this.web(cx, "library:0");
    } else if (page === "pins") {
      if (this.connected) this.loadPins(cx);
    } else {
      this.web(cx, page);
    }
    cx.notify();
  }

  web(cx, action, initial = false) {
    if (this.loading) return;
    this.loading = action.split(":")[0];
    this.webError = this.message = "";
    cx.notify();
    cx.spawn(async cx => {
      try {
        const advancing = action.startsWith("advance:");
        let result = await request("web:" + action);
        if (initial && !result.connected) this.page = "pins";
        if ((advancing || action === "local") && result.error) {
          const error = result.error;
          await this.refresh(cx, 0);
          result = { ...await request("web:" + this.page), error };
        }
        const message = result.message;
        if (!result.error && (result.played || /^(local$|local-stop$|local-forget$|playlist:|transfer:|connect:|disconnect$)/.test(action)))
          await this.refresh(cx, message || result.played ? 650 : 0);
        if ((result.played && this.page === "queue") || (message && /^(transfer:|local)/.test(action))) {
          result = await request("web:" + this.page);
        }
        this.connected = result.connected;
        this.webError = result.error || "";
        this.message = message || "";
        if (action.startsWith("connect:") && result.connected) this.page = "queue";
        if (result.items) {
          if (this.page === "devices") {
            this.localError = result.localError;
            if (this.localError && action === "local") this.message = "";
            this.authorized = result.authorized;
            this.running = result.running;
          }
          this.tracks = result.items;
          if (this.page === "library")
            for (const item of this.tracks) if (item.art) this.pinArt.set(item.id, item.art);
          const tracks = this.tracks, page = this.page;
          cx.spawn(async cx => this.loadArt(cx, tracks, page));
          this.queueKey = result.key;
          this.positions = result.positions;
          this.more = result.more;
          if (action.startsWith("library:")) this.offset = Number(action.slice(8));
        }
        if (result.liked != null) this.liked = result.liked;
        if (action === "disconnect" || !result.connected) {
          this.tracks = [];
          this.liked = null;
          this.pinArt.clear();
          this.query.set_value("");
        }
        if (this.connected || action === "disconnect") {
          this.client.set_value("");
          this.focus.focus();
        }
      } catch {
        this.webError = "Falha na conexão. Tente novamente.";
      } finally {
        this.loading = "";
        cx.notify();
      }
    });
  }

  connect(cx) {
    const id = this.client.value().trim();
    if (/^[a-fA-F0-9]{32}$/.test(id)) this.web(cx, "connect:" + id);
    else {
      this.webError = "Informe o Client ID de 32 caracteres.";
      cx.notify();
    }
  }

  search(cx) {
    const text = this.query.value().trim();
    if (text && !this.loading) {
      this.tracks = [];
      this.web(cx, "search:" + text);
    }
  }

  login(section) {
    return section.child(div().text_color(muted).child("Opcional · Spotify Premium e app pessoal"))
      .child(row().h(32).px(8).rounded(5).bg("#15171a").child(Input.new(this.client).flex_1().text_color(white)))
      .child(row().justify_between()
        .child(button("instructions", "Como configurar ↗", cx => this.send(cx, "setup")).p(4))
        .child(button("connect", "Conectar", cx => this.connect(cx)).rounded(15).px(14).py(5).bg(green).text_color("#101512")));
  }

  online(section) {
    const page = this.page;
    if (this.loading) {
      const text = this.loading === "advance" ? "Avançando até a música…" :
        this.loading === "local-auth" ? "Autorize o spotifyd no navegador com a mesma conta do Spotify." :
        this.loading === "local" ? "Conectando o player deste PC…" :
        this.loading === "connect" ? "Autorize no navegador e volte ao Herdr." : "Aguarde…";
      return section.child(div().py(10).text_color(muted).child(text));
    }
    if ((this.webError || this.message) && !(page === "devices" && this.localError && this.localError === this.webError))
      section.child(div().text_size(11).text_color(this.webError ? "#ffc197" : green).child(this.webError || this.message));
    if (page === "search" && this.connected !== false) {
      section.child(row().gap(8).child(row().flex_1().h(30).px(8).rounded(5).bg("#15171a")
        .child(Input.new(this.query).flex_1().text_color(white)))
        .child(button("go", "Buscar", cx => this.search(cx)).p(6).text_color(green)));
    } else if (!this.connected) return this.login(section);
    if (page === "account") return section
      .child(div().text_size(15).child("Spotify conectado"))
      .child(div().text_color(muted).child("A autorização está no cofre do Linux."))
      .child(button("disconnect", "Desconectar", cx => this.web(cx, "disconnect")).p(8).bg("#34383b"));
    if (page !== "search") {
      const title = { queue: "Próximas músicas", devices: "Spotify Connect", history: "Ouvidas recentemente", library: "Playlists da conta" };
      const heading = row().justify_between().child(div().text_size(14).child(title[page]));
      if (page === "devices" && !this.localError) {
        const label = this.authorized ? "Tocar neste PC" : "Autorizar este PC ↗";
        const action = this.authorized ? "local" : "local-auth";
        heading.child(button("local", label, cx => this.web(cx, action),
          this.authorized ? "Transferir para este computador" : "Instalar e autorizar o spotifyd, cliente não oficial")
          .px(9).py(5).rounded(14).bg(green).text_color("#101512"));
      }
      if (page === "library") {
        const nav = row().gap(8);
        if (this.offset) nav.child(button("prev", "Anterior", cx => this.web(cx, "library:" + (this.offset - 50))).p(4));
        if (this.more) nav.child(button("more", "Próxima", cx => this.web(cx, "library:" + (this.offset + 50))).p(4));
        heading.child(nav);
      }
      section.child(heading.child(button("reload", "Atualizar", cx => this.openPage(cx, page)).p(4).text_color(green)));
    }
    if (page === "devices") {
      if (!this.authorized)
        section.child(div().text_size(11).text_color(muted).child("O spotifyd é um cliente não oficial. O navegador só abre para autorizar."));
      else {
        const local = row().gap(6).text_size(11).text_color(muted);
        const status = this.localError || (this.running ? "Player local ligado" : "Player local autorizado");
        local.child(div().flex_1().text_color(this.localError ? "#ffc197" : muted).child(status));
        if (this.running) local.child(button("local-stop", "Encerrar", cx => this.web(cx, "local-stop")).p(4));
        section.child(local.child(button("local-forget", "Desvincular PC", cx => this.web(cx, "local-forget")).p(4)));
      }
    }
    if (!this.tracks.length) {
      const empty = page === "devices" ? "Nenhum dispositivo ativo." :
        page === "search" && !this.query.value().trim() ? "Pesquise uma música ou artista." : "Nenhum item encontrado.";
      return this.webError ? section : section.child(div().py(6).text_color(muted).child(empty));
    }
    const list = v_flex().id("list-" + page + "-" + this.offset).flex_1().min_h(0).overflow_y_scrollbar();
    this.tracks.forEach((item, i) => {
      const { title, artist, seconds, uri, id } = item;
      const key = page + "-" + i;
      const line = row().h(page === "queue" ? 42 : 38).flex_shrink_0().gap(6);
      if (page === "devices") {
        const text = item.active ? "Ativo" : item.restricted ? "Indisponível" : "Transferir";
        line.child(div().flex_1().truncate().child(title + " · " + item.kind));
        line.child(item.active || item.restricted ? div().text_color(item.active ? green : muted).child(text) :
          button(key, text, cx => this.web(cx, "transfer:" + id)).p(5).text_color(green));
      } else if (page === "library") {
        line.child(button(key, row().gap(9).child(this.thumbnail(item.art, true))
          .child(div().w(269).truncate().child(title)), cx => this.web(cx, "playlist:" + id),
          "Tocar no dispositivo ativo").flex_1().justify_start().p(4));
        line.child(pins().some(p => p.id === id) ? div().text_color(muted).child("Fixada") :
          button("pin-" + i, "+ Fixar", () => setShared(pinsKey, [{id, name: title}, ...pins()])).p(5).text_color(green));
      } else {
        const song = row().gap(9).child(this.thumbnail(item.art))
          .child(v_flex().w(264).child(div().truncate().child(title))
          .child(div().truncate().text_size(11).text_color(muted).child(artist)));
        const action = page === "queue" ? "advance:" + this.positions[i] + ":" + this.queueKey : "select:" + uri;
        const hint = page === "queue" ? "Avançar até esta música" : "Tocar no dispositivo ativo";
        line.child(uri ? button(key, song, cx => this.web(cx, action),
          hint + " · Botão direito para abrir no Spotify").on_mouse_down("right", (_, cx) => this.send(cx, uri))
          .flex_1().justify_start().p(3) : song.text_color(muted));
        line.child(div().text_size(11).text_color(muted).child(clock(seconds)));
        if (uri) line.child(button("add-" + i, "+", cx => this.web(cx, "enqueue:" + uri),
          "Adicionar à fila").size(30).text_size(18).text_color(green));
      }
      list.child(line);
    });
    return section.child(list);
  }

  favorite(cx) {
    this.saving = !this.saving;
    this.editing = false;
    this.liked = null;
    this.savedUri = itemUri(this.song.url);
    this.savedTitle = this.song.title;
    this.message = "";
    this.webError = "";
    if (this.saving && this.savedUri.startsWith("spotify:track:")) this.web(cx, "liked:" + this.savedUri);
    cx.notify();
  }

  favoriteMenu(section) {
    section.child(row().justify_between().child(div().w(335).truncate().child(this.savedTitle || "Selecione uma faixa"))
      .child(button("back", "Voltar", cx => this.favorite(cx)).p(5)));
    if (this.loading) return section.child("Consultando…");
    if (this.webError) section.child(div().text_color("#ffc197").child(this.webError));
    const uri = this.savedUri;
    if (!uri) return section;
    if (this.liked != null) section.child(button("like", this.liked ? "Remover das curtidas" : "Curtir música",
      cx => this.web(cx, (this.liked ? "unlike:" : "like:") + uri)).p(8).bg("#254936"));
    if (this.connected && uri.startsWith("spotify:track:")) section.child(button("enqueue", "Adicionar à fila",
      cx => this.web(cx, "enqueue:" + uri)).p(6));
    if (this.message) section.child(div().text_color(green).child(this.message));
    return section.child(button("save", "Abrir no Spotify ↗", cx => this.send(cx, uri)).p(6).text_color(muted));
  }


  playlists() {
    const section = v_flex().flex_1().min_h(0).px(18).py(8).gap(5);
    if (this.saving) return this.favoriteMenu(section);
    if (this.page !== "pins") return this.online(section);
    const grid = !!shared(gridKey);
    const tabs = row().gap(4).child(div().text_size(14).child("Playlists fixadas")).child(div().flex_1());
    if (!this.editing) {
      for (const [mode, label] of [[false, "Lista"], [true, "Grade"]]) {
        const choice = button("pins-" + label, label, () => setShared(gridKey, mode)).px(8).py(4);
        tabs.child(grid === mode ? choice.bg("#19372c").text_color(green) : choice.text_color(muted));
      }
    }
    section.child(tabs.child(button("edit", this.editing ? "Cancelar" : "+ Fixar", cx => this.edit(cx, !this.editing)).p(5)));
    if (this.editing) {
      for (const input of [this.name, this.link]) section.child(row().h(31).px(8).rounded(5).bg("#15171a")
        .child(Input.new(input).flex_1().text_color(white)));
      return section.child(row().justify_between().child(div().text_color("#ffc197").text_size(11).child(this.note))
        .child(button("save-pin", "Salvar", cx => this.save(cx)).rounded(14).px(14).py(5).bg(green).text_color("#0a1911")));
    }
    const list = v_flex().id(grid ? "pins-grid" : "pins").flex_1().min_h(0).overflow_y_scrollbar();
    const saved = pins();
    if (!saved.length) list.child(div().py(9).text_color(muted).child("Use + Fixar para adicionar uma playlist."));
    let line;
    saved.forEach(({ id, name }, index) => {
      if (!grid || index % 5 === 0) {
        line = row().h(grid ? 69 : 39).gap(grid ? 5 : 0).flex_shrink_0();
      }
      const badge = this.thumbnail(this.pinArt.get(id), true, grid ? 44 : 32);
      const remove = button("remove-" + id, "−", () => setShared(pinsKey, pins().filter(p => p.id !== id)),
        "Desafixar " + name).size(grid ? 18 : 24).text_color(muted);
      const play = content => button(id, content, cx => this.send(cx, "play:playlist:" + id),
        name + " · Reproduzir · Botão direito para abrir no Spotify")
        .on_mouse_down("right", (_, cx) => this.send(cx, "spotify:playlist:" + id));
      if (grid) {
        const tile = v_flex().items_center().gap(3).child(badge)
          .child(div().w(72).truncate().text_center().text_size(11).child(name));
        line.child(div().relative().w(77).child(play(tile).w(77).py(2))
          .child(div().absolute().top_0().right_0().rounded(9).bg("#17191c").child(remove)));
      } else {
        line.child(play(row().gap(10).child(badge).child(div().w(321).truncate().child(name)))
          .flex_1().justify_start().p(3)).child(remove);
      }
      if (!grid || index % 5 === 4 || index === saved.length - 1) list.child(line);
    });
    return section.child(list);
  }

  render() {
    if (!this.panel) return this.bar();
    const status = this.failed ? "Sem conexão" : this.song.restricted ? "Só leitura" : this.song.playing ? "Tocando agora" : this.song.title ? "Pausado" : "Em espera";
    const device = this.song.device ? status + " · " + this.song.device : status;
    const header = row().h(46).px(18).gap(11).bg("#101512")
      .child(icon("disc", 24)).child(div().text_size(17).font_weight(700).child("Spotify"))
      .child(div().flex_1()).child(meter(this.song.playing)).child(div().max_w(226).truncate().text_color(muted).child(device))
      .child(button("close", "×", () => closeOverlay(this.panel), "Fechar").size(23));
    const modes = row().gap(7).px(18).h(32).bg("#101b17").text_size(12).flex_shrink_0();
    if (this.song.shuffle != null) modes.child(button("shuffle", "Aleatório", cx => this.send(cx, "shuffle"))
      .px(7).py(4).text_color(this.song.shuffle ? green : muted));
    if (this.song.repeat) modes.child(button("repeat", {None: "Repetir", Track: "Repetir faixa", Playlist: "Repetir lista"}[this.song.repeat] || "Repetir",
      cx => this.send(cx, "repeat")).px(7).py(4).text_color(this.song.repeat === "None" ? muted : green));
    modes.child(div().flex_1()).child(button("devices", "Dispositivos", cx => this.openPage(cx, "devices"))
      .px(7).py(4).text_color(this.page === "devices" ? green : white));
    const nav = row().px(12).h(40).justify_between().bg("#191e20").flex_shrink_0();
    for (const [page, label] of Object.entries({pins:"Fixadas", queue:"Fila", search:"Buscar", history:"Histórico", library:"Biblioteca"})) {
      const selected = this.page === page && !this.saving;
      nav.child(button("tab-" + page, label, cx => this.openPage(cx, page)).py(5).px(8)
        .bg(selected ? "#19372c" : "#191e20").text_color(selected ? green : white));
    }
    const footer = row().justify_between().h(38).border_t(1).border_color("#404145").px(13).flex_shrink_0()
      .child(button("search", "Buscar no Spotify ↗", cx => this.send(cx, "spotify:search")).p(5))
      .child(button("library", "Músicas curtidas ↗", cx => this.send(cx, "spotify:collection:tracks")).p(5))
      .child(button("account", "Conta", cx => this.openPage(cx, "account")).p(5).text_color(this.page === "account" ? green : white));
    return v_flex().size_full().text_color(white).text_size(12.5).bg("#252629").track_focus(this.focus)
      .on_key_down((event, cx) => {
        const typing = this.editing || (!this.saving && this.page !== "pins" && (!this.connected || this.page === "search"));
        if (!typing && shortcuts[event.keystroke]) this.command(cx, shortcuts[event.keystroke]);
      }).child(header).child(this.details()).child(this.transport()).child(modes).child(nav).child(this.playlists()).child(footer);
  }
}
