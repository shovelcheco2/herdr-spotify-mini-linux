import { div, svg } from "gpui-kit";
import { h_flex, Slider, SliderTrack, SliderIndicator, SliderThumb } from "gpui-base";
import { keys } from "herdr";

export const green = "#1ed760", white = "#f5fcf7", muted = "#bdd1c7";
export const row = () => h_flex().items_center();
export const icon = (name, size) => svg("mods/spotify-mini/icons/" + name + ".svg").size(size);
export const clock = s => Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");

export function button(id, content, action, hint = "") {
  const b = row().id(id).justify_center().rounded(6).cursor_pointer()
    .hover(el => el.bg("#ffffff18")).on_click((_, cx) => action(cx)).child(content);
  if (hint) {
    const key = keys().find(k => k.action === "spotify-mini." + id)?.keys;
    b.tooltip(hint + (key ? "  ·  " + key.replace(/-/g, "+") : ""));
  }
  return b;
}

export function meter(playing) {
  return h_flex().items_end().gap(2).h(14).children([7, 13, 9].map((h, i) => {
    const bar = div().id("band-" + i).rounded(1).w(2).h(h).bg(playing ? green : "#999b9e");
    return playing ? bar.loop("height", { from: 2, to: 12 + i, period: [440, 690, 550][i] }) : bar;
  }));
}

export function slider(state) {
  return Slider.new(state).flex_1().child(
    SliderTrack.new(state).flex().items_center().h(26).w_full().child(
      SliderIndicator.new(state).relative().w_full().h(4).rounded(2).bg("#3b4b44")
        .range_style(fill => fill.rounded(2).bg(green))
        .child(SliderThumb.new(state).size(12).rounded(6).bg(white).ml(-6).mt(-4))));
}

export class Marquee {
  constructor(id) {
    this.id = id;
  }

  render(text, width, size) {
    if (this.text !== text) {
      this.text = text;
      this.distance = 0;
      this.end = false;
      this.motion = null;
    }
    const id = this.id + "-" + text;
    const duration = Math.max(2200, this.distance * 45);
    const line = div().id(id).relative().flex_shrink_0().whitespace_nowrap().text_size(size)
      .left(this.end ? -this.distance : 0).transition("left", { duration, easing: "ease-in-out" })
      .on_size_change((bounds, cx) => {
        if (this.text !== text) return;
        const distance = Math.max(0, Math.ceil(bounds.width - width));
        if (distance === this.distance) return;
        this.distance = distance;
        this.end = false;
        const motion = this.motion = {};
        if (!distance) return;
        cx.spawn(async cx => {
          await cx.sleep(2000);
          while (this.motion === motion) {
            this.end = !this.end;
            cx.notify();
            await cx.sleep(Math.max(2200, distance * 45) + 2000);
          }
        });
      }).child(text);
    return row().w(width).overflow_hidden().child(line);
  }
}
