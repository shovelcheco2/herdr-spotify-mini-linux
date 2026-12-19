import { View, div, image } from "gpui-kit";
import { Input, InputState, SliderState, v_flex } from "gpui-base";
import { appHome, checking, closeOverlay, exec, nextCommand, notify, openOverlay, props,
  setShared, shared, theme, window } from "herdr";
import { button, clock, green, icon, Marquee, meter, muted, row, slider, white } from "./ui.js";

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

async function request(action) {
  const r = await exec("/usr/bin/python3", ["-B", appHome() + "/mods/spotify-mini/player.py", action], { on: null, timeout: action.startsWith("web:connect:") ? 220000 : 30000 });
  if (r.code) throw Error(r.stderr);
  return JSON.parse(r.stdout);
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
      this.saving = props()?.save;
    }
    if (checking()) return;
    if (!this.panel) {
      setShared(panelKey, null);
      cx.spawn(async cx => {
        for (;;) this.command(cx, await nextCommand());
      });
    } else {
      setShared(panelKey, this.panel);
      cx.timer.every(1000, cx => {
        if (this.song.playing && window()?.visible) cx.notify();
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
          wait = true;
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
    this.song = song;
    this.failed = false;
    this.received = Date.now();
    if (this.panel) {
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
    const play = action.startsWith("play:") && this.song.active && window()?.active;
    const token = play ? {} : null;
    this.pendingPlay = token;
    cx.spawn(async cx => {
      try {
        await request(action);
        if (play) this.keepFocus(cx, token);
        if (action.startsWith("spotify:") || action === "setup") return;
        await cx.sleep(200);
        this.revision = (this.revision || 0) + 1;
        this.update(cx, await request("bar"));
      } catch {
        notify({ title: "Spotify Mini", body: "O Spotify não respondeu ao comando.", level: "error" });
      }
    });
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
    } else if (shared(offKey)) {
      notify({ title: "Spotify Mini", body: "Use Ativar ou desativar na paleta de comandos." });
    } else if (cmd === "nomes") {
      setShared(hiddenKey, !shared(hiddenKey));
    } else if (cmd === "abrir" && panel) {
      closeOverlay(panel);
    } else if (cmd === "salvar" && this.panel) {
      this.saving = !this.saving;
      this.editing = false;
    } else if (cmd === "abrir" || cmd === "salvar") {
      if (panel) closeOverlay(panel);
      openOverlay({ mod: "spotify-mini", kind: "dialog", width: 450, height: 464, props: { save: cmd === "salvar" } });
    } else if (commands[cmd] && this.song.active) {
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
  }

  controls(compact) {
    const { playing, url } = this.song;
    const control = (cmd, asset, hint) => {
      const main = cmd === "play" && !compact;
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

  details() {
    const s = this.song;
    const elapsed = (s.position || 0) + (s.playing ? Math.floor((Date.now() - this.received) / 1000) : 0);
    const pos = Math.min(elapsed, s.length || elapsed);
    const art = div().size(86).rounded(5).overflow_hidden().bg("#0b1712")
      .child(this.cover ? image(this.cover).size(86) : icon("disc", 86).text_color("#456358"));
    const info = v_flex().gap(6)
      .child(this.title.render(s.title || "Spotify", 310, 22))
      .child(this.artist.render(s.artist || (s.active ? "Escolha uma faixa" : "Abra o Spotify para começar"), 310, 15).text_color("#d1e7db"))
      .child(div().w(310).truncate().text_color(muted).child(s.album || ""));
    const progress = div().flex_1().h(3).rounded(2).bg("#445c4d")
      .child(div().h(3).rounded(2).bg("#b7e8c8").w((s.length ? pos / s.length * 100 : 0) + "%"));
    return v_flex().bg("#1b3328").px(18).py(12).gap(9)
      .child(row().gap(16).child(art).child(info))
      .child(row().gap(8).text_size(11).child(clock(pos)).child(progress).child(clock(s.length || 0)));
  }

  transport() {
    const bar = row().h(61).px(18).gap(13).bg("#101b17").flex_shrink_0();
    if (!this.song.active) return bar.child(button("start", "Abrir Spotify ↗", cx => this.send(cx, "spotify:search")).text_color(green).p(6));
    bar.child(this.controls(false));
    if (this.song.volume != null) bar.child(row().flex_1().gap(12).text_color(muted)
      .child("Volume").child(slider(this.volume)).child(div().w(36).child(Math.round(this.volume.value()) + "%")));
    return bar;
  }

  web(cx, action) {
    if (this.loading) return;
    this.loading = action;
    this.webError = "";
    cx.notify();
    cx.spawn(async cx => {
      try {
        let result = await request("web:" + action);
        if (result.played) {
          await cx.sleep(650);
          result = await request("web:queue");
        }
        this.connected = result.connected;
        this.webError = result.error || "";
        this.tracks = result.items || [];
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

  queue(section) {
    section.py(5).gap(3);
    const header = row().justify_between().child(div().text_size(14).child("Fila do Spotify"));
    const actions = row().gap(6);
    if (this.connected && !this.loading) {
      actions.child(button("reload", "Atualizar", cx => this.web(cx, "queue")).p(5).text_color(green))
        .child(button("disconnect", "Desconectar", cx => this.web(cx, "disconnect")).p(5));
    }
    actions.child(button("pins-tab", "Voltar", cx => {
      this.inQueue = false;
      this.focus.focus();
      cx.notify();
    }).p(5));
    section.child(header.child(actions));
    if (this.loading) {
      const label = this.loading.startsWith("connect:") ? "Autorize no navegador e volte ao Herdr." :
        this.loading.startsWith("select:") ? "Iniciando faixa…" : "Aguarde…";
      return section.child(div().py(10).text_color(muted).child(label));
    }
    if (this.webError) section.child(div().text_size(11).text_color("#ffc197").child(this.webError));
    if (!this.connected) {
      return section.child(div().text_color(muted).child("Opcional · Spotify Premium e app pessoal"))
        .child(row().h(30).px(8).rounded(5).bg("#15171a").child(Input.new(this.client).flex_1().text_color(white)))
        .child(row().justify_between()
          .child(button("instructions", "Como configurar ↗", cx => this.send(cx, "setup")).p(4))
          .child(button("connect", "Conectar", cx => this.connect(cx)).rounded(15).px(14).py(5).bg(green).text_color("#101512")));
    }
    if (this.webError) return section;
    if (!this.tracks.length) return section.child(div().text_color(muted).child("Fila vazia. Toque uma música e atualize."));
    section.child(div().text_size(11).text_color(muted).child("Tocar no dispositivo ativo pode alterar a ordem da fila."));
    const list = v_flex().id("queue").flex_1().min_h(0).overflow_y_scrollbar();
    this.tracks.forEach(({ title, artist, seconds, uri }, i) => {
      const line = row().gap(8).child(div().w(22).text_color(muted).child(String(i + 1)))
        .child(v_flex().w(322).child(div().truncate().child(title))
          .child(div().truncate().text_size(11).text_color(muted).child(artist)))
        .child(div().text_size(11).text_color(muted).child(clock(seconds)));
      list.child(uri ? button("track-" + i, line, cx => this.web(cx, "select:" + uri),
        "Tocar no dispositivo ativo").h(36).flex_shrink_0().justify_start().px(3) :
        line.h(36).flex_shrink_0().px(3).text_color(muted));
    });
    return section.child(list);
  }

  playlists() {
    const section = v_flex().flex_1().min_h(0).px(18).py(10).gap(6);
    if (this.saving) {
      const uri = itemUri(this.song.url);
      section.child(row().justify_between().child("Salvar nas músicas curtidas")
        .child(button("back", "Voltar", cx => this.command(cx, "salvar")).p(5)));
      if (uri) section.child(button("save", "Abrir faixa no Spotify para salvar ↗", cx => this.send(cx, uri)).p(8).bg("#33483d"))
        .child(div().text_color(muted).child("No Spotify, Alt + Shift + B alterna entre curtir e descurtir."));
      else section.child("Selecione uma faixa no Spotify.");
      return section;
    }
    if (this.inQueue) return this.queue(section);
    const tabs = row().gap(14).child(div().text_size(14).child("Playlists fixadas"));
    if (!this.editing) tabs.child(button("queue-tab", "Fila", cx => {
      this.inQueue = true;
      this.web(cx, "queue");
      cx.notify();
    }, "Ver próximas músicas").px(9).py(5).text_color(green).bg("#19372c"));
    section.child(row().justify_between().child(tabs)
      .child(button("edit", this.editing ? "Cancelar" : "+ Fixar", cx => this.edit(cx, !this.editing)).p(5)));
    if (this.editing) {
      for (const input of [this.name, this.link]) section.child(row().h(31).px(8).rounded(5).bg("#15171a")
        .child(Input.new(input).flex_1().text_color(white)));
      return section.child(row().justify_between().child(div().text_color("#ffc197").text_size(11).child(this.note))
        .child(button("save-pin", "Salvar", cx => this.save(cx)).rounded(14).px(14).py(5).bg(green).text_color("#0a1911")));
    }
    const list = v_flex().id("pins").flex_1().min_h(0).overflow_y_scrollbar();
    if (!pins().length) list.child(div().py(9).text_color(muted).child("Use + Fixar para adicionar uma playlist."));
    pins().forEach(({ id, name }, i) => {
      const badge = row().size(28).justify_center().rounded(4).bg(["#594b73", "#34516a", "#456053", "#755045"][i % 4]).child(icon("list", 16));
      list.child(row().h(39).flex_shrink_0()
        .child(button(id, row().gap(10).child(badge).child(div().w(325).truncate().child(name)),
          cx => this.send(cx, "play:playlist:" + id), "Reproduzir · Botão direito para abrir no Spotify")
          .on_mouse_down("right", (_, cx) => this.send(cx, "spotify:playlist:" + id))
          .flex_1().justify_start().p(3))
        .child(button("remove-" + id, "−", () => setShared(pinsKey, pins().filter(p => p.id !== id)), "Desafixar").size(24)));
    });
    return section.child(list);
  }

  render() {
    if (!this.panel) return this.bar();
    const status = this.failed ? "Sem conexão" : this.song.playing ? "Tocando agora" : this.song.title ? "Pausado" : "Em espera";
    const header = row().h(46).px(18).gap(11).bg("#101512")
      .child(icon("disc", 24)).child(div().text_size(17).font_weight(700).child("Spotify"))
      .child(div().flex_1()).child(meter(this.song.playing)).child(div().text_color(muted).child(status))
      .child(button("close", "×", () => closeOverlay(this.panel), "Fechar").size(23));
    const footer = row().justify_between().h(38).border_t(1).border_color("#404145").px(13)
      .child(button("search", "Buscar no Spotify ↗", cx => this.send(cx, "spotify:search")).p(5))
      .child(button("library", "Músicas curtidas ↗", cx => this.send(cx, "spotify:collection:tracks")).p(5));
    return v_flex().size_full().text_color(white).text_size(12.5).bg("#252629").track_focus(this.focus)
      .on_key_down((event, cx) => {
        if (!this.editing && !(this.inQueue && !this.connected) && shortcuts[event.keystroke]) this.command(cx, shortcuts[event.keystroke]);
      }).child(header).child(this.details()).child(this.transport()).child(this.playlists()).child(footer);
  }
}
