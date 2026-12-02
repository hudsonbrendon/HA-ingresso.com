/* Ingresso.com card — programação do cinema (dias, formatos, sessões, preços, trailer,
 * compra) e estreias/em cartaz da cidade. Servido pela integração `ingresso`. */

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const safeUrl = (u) => (typeof u === "string" && /^https:\/\//.test(u) ? u : "");
const money = (v) => (v ? `R$ ${Number(v).toFixed(2).replace(".", ",")}` : "");
const hm = (min) => (min ? `${Math.floor(min / 60)}h${String(min % 60).padStart(2, "0")}` : "");
const inkFor = (hex) => {
  const m = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(hex || "");
  if (!m) return "#fff";
  const [r, g, b] = m.slice(1).map((x) => parseInt(x, 16));
  return 0.299 * r + 0.587 * g + 0.114 * b > 170 ? "#1c1c1c" : "#fff";
};
const WD = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
const dayLabel = (iso) => {
  const [y, m, d] = iso.split("-").map(Number);
  const day = new Date(y, m - 1, d);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const diff = Math.round((day - today) / 86400000);
  if (diff === 0) return "Hoje";
  if (diff === 1) return "Amanhã";
  return `${WD[day.getDay()]} ${String(d).padStart(2, "0")}/${String(m).padStart(2, "0")}`;
};

const STYLE = `
  :host { --ing-radius: var(--ha-card-border-radius, 16px); }
  ha-card { padding: 16px; overflow: hidden; }
  .head { display: flex; align-items: center; gap: 12px; }
  .logo { width: 44px; height: 44px; border-radius: 12px; flex: none; display: grid; place-items: center;
    color: #fff; font-weight: 700; font-size: 18px; background: var(--ing-color, var(--primary-color)); }
  .logo img { width: 30px; height: 30px; filter: brightness(0) invert(1); }
  .name { font-size: 17px; font-weight: 600; line-height: 1.2; color: var(--primary-text-color); }
  .sub { font-size: 12.5px; color: var(--secondary-text-color); margin-top: 2px; }
  .grow { flex: 1; min-width: 0; }
  .actions { display: flex; gap: 2px; }
  .icon-btn { --mdc-icon-size: 20px; width: 36px; height: 36px; border-radius: 50%; border: 0; cursor: pointer;
    display: grid; place-items: center; background: transparent; color: var(--secondary-text-color); text-decoration: none; }
  .icon-btn:hover { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .icon-btn.spin ha-icon { animation: spin 1s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .status { margin-top: 12px; padding: 10px 12px; border-radius: 12px; background: var(--secondary-background-color);
    font-size: 13px; color: var(--primary-text-color); display: flex; gap: 8px; align-items: center; }
  .status ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .status b { font-weight: 600; }
  .chips { display: flex; gap: 6px; overflow-x: auto; scrollbar-width: none; margin-top: 12px; padding-bottom: 2px; }
  .chips::-webkit-scrollbar { display: none; }
  .chip { flex: none; border: 1px solid var(--divider-color); background: transparent; color: var(--primary-text-color);
    border-radius: 999px; padding: 6px 12px; font: inherit; font-size: 13px; cursor: pointer; white-space: nowrap; }
  .chip.small { padding: 4px 10px; font-size: 12px; }
  .chip.on { background: var(--primary-text-color); color: var(--card-background-color, #fff); border-color: transparent; }
  .movies { margin-top: 8px; }
  .movie { display: flex; gap: 12px; padding: 14px 0; border-top: 1px solid var(--divider-color); }
  .movie:first-child { border-top: 0; }
  .poster { width: 76px; height: 112px; border-radius: 10px; object-fit: cover; flex: none; cursor: pointer;
    background: var(--secondary-background-color); }
  .title { display: flex; gap: 8px; align-items: flex-start; }
  .title h3 { margin: 0; font-size: 15px; font-weight: 600; line-height: 1.25; color: var(--primary-text-color); cursor: pointer; flex: 1; }
  .rating { flex: none; min-width: 22px; height: 22px; padding: 0 4px; box-sizing: border-box; border-radius: 6px; color: #fff;
    font-size: 11.5px; font-weight: 700; display: grid; place-items: center; }
  .meta { font-size: 12.5px; color: var(--secondary-text-color); margin-top: 3px; }
  .tags { display: flex; gap: 6px; margin-top: 6px; flex-wrap: wrap; }
  .tag { font-size: 11px; font-weight: 600; padding: 2px 7px; border-radius: 6px; background: var(--secondary-background-color);
    color: var(--secondary-text-color); text-decoration: none; display: inline-flex; gap: 4px; align-items: center; }
  .tag ha-icon { --mdc-icon-size: 14px; }
  a.tag:hover { color: var(--primary-text-color); }
  .tag.presale { background: rgba(255, 179, 0, .18); color: #b77900; }
  .sessions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .session { border: 1px solid var(--divider-color); border-radius: 10px; padding: 5px 9px; text-decoration: none;
    color: var(--primary-text-color); display: flex; flex-direction: column; min-width: 52px; }
  a.session:hover { border-color: var(--primary-text-color); }
  .session .t { font-size: 14px; font-weight: 600; }
  .session .f { font-size: 10.5px; color: var(--secondary-text-color); font-weight: 600; letter-spacing: .02em; }
  .session .p { font-size: 10.5px; color: var(--secondary-text-color); }
  .session.past { opacity: .35; pointer-events: none; }
  .session.off { text-decoration: line-through; opacity: .5; pointer-events: none; }
  .details { font-size: 12.5px; color: var(--secondary-text-color); margin-top: 8px; line-height: 1.45; }
  .details b { color: var(--primary-text-color); font-weight: 600; }
  .empty { padding: 24px 0 12px; text-align: center; color: var(--secondary-text-color); font-size: 14px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 14px 12px; margin-top: 14px; }
  .item { display: flex; flex-direction: column; gap: 6px; min-width: 0; text-decoration: none; color: inherit; position: relative; }
  .item img { width: 100%; aspect-ratio: 2/3; object-fit: cover; border-radius: 10px; background: var(--secondary-background-color); }
  .item .badge { position: absolute; top: 6px; left: 6px; font-size: 11px; font-weight: 700; padding: 3px 7px; border-radius: 7px;
    background: rgba(0,0,0,.72); color: #fff; }
  .item .tt { font-size: 13px; font-weight: 600; line-height: 1.25; color: var(--primary-text-color);
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .item .mm { font-size: 11.5px; color: var(--secondary-text-color); }
  .item .play { position: absolute; top: 6px; right: 6px; width: 28px; height: 28px; border-radius: 50%; background: rgba(0,0,0,.6);
    color: #fff; display: grid; place-items: center; --mdc-icon-size: 16px; }
  .err { color: var(--error-color); font-size: 13px; margin-top: 12px; }
`;

class IngressoCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("Defina `entity` (sensor de um cinema ou da cidade da Ingresso.com)");
    this._config = { max_days: 14, ...config };
    this._date = null;
    this._format = null;
    this._open = new Set();
    this._schedule = null;
    this._city = null;
    this._tab = config.tab || "em_breve";
  }

  static getStubConfig(hass) {
    const e = Object.keys(hass.states).find((id) => id.startsWith("sensor.") && hass.states[id].attributes.theater_id);
    return { entity: e || "sensor.cinema_filmes_em_cartaz" };
  }

  getCardSize() {
    return 10;
  }

  getGridOptions() {
    return { columns: 12, rows: "auto", min_columns: 6 };
  }

  connectedCallback() {
    this._timer = setInterval(() => this._render(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    }
    const stamp = st && st.last_updated;
    if (stamp !== this._stamp) {
      this._stamp = stamp;
      this._load();
    }
  }

  get _isTheater() {
    const st = this._hass.states[this._config.entity];
    return !!(st && st.attributes.theater_id);
  }

  async _call(service, data) {
    const r = await this._hass.callWS({
      type: "call_service",
      domain: "ingresso",
      service,
      service_data: { entity_id: this._config.entity, ...data },
      return_response: true,
    });
    return r.response;
  }

  async _load() {
    this._error = null;
    const t = new Date();
    const todayIso = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    if (this._date && this._date < todayIso) this._date = null;
    try {
      if (this._isTheater) {
        this._schedule = await this._call("get_schedule", this._date ? { date: this._date } : {});
        this._date = this._schedule.date;
      } else {
        this._city = await this._call("get_movies", {});
      }
    } catch (e) {
      this._error = e.message || String(e);
    }
    this._loading = false;
    this._render();
  }

  _onClick(ev) {
    const el = ev.target.closest("[data-act]");
    if (!el) return;
    const { act, v } = el.dataset;
    if (act === "date") {
      this._date = v;
      this._format = null;
      this._load();
    } else if (act === "format") {
      this._format = this._format === v ? null : v;
      this._render();
    } else if (act === "toggle") {
      this._open.has(v) ? this._open.delete(v) : this._open.add(v);
      this._render();
    } else if (act === "tab") {
      this._tab = v;
      this._render();
    } else if (act === "refresh") {
      const st = this._hass.entities?.[this._config.entity];
      const btn = Object.values(this._hass.entities || {}).find(
        (e) => e.device_id && st && e.device_id === st.device_id && e.entity_id.startsWith("button.")
      );
      this._loading = true;
      this._render();
      if (btn) this._hass.callService("button", "press", { entity_id: btn.entity_id });
      else this._load();
      setTimeout(() => this._loading && this._load(), 8000);
    }
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const st = this._hass.states[this._config.entity];
    let body;
    if (!st) body = `<div class="err">Entidade ${esc(this._config.entity)} não encontrada</div>`;
    else body = this._isTheater ? this._theaterHtml(st) : this._cityHtml(st);
    if (!this._root) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card><div id="root"></div></ha-card>`;
      this._root = this.shadowRoot.getElementById("root");
    }
    const keep = this._root.querySelector(".chips")?.scrollLeft;
    this._root.innerHTML = body;
    if (keep) this._root.querySelector(".chips").scrollLeft = keep;
  }

  _theaterHtml(st) {
    const a = st.attributes;
    const s = this._schedule;
    const now = Date.now();
    const maps = a.latitude ? `https://www.google.com/maps/search/?api=1&query=${a.latitude},${a.longitude}` : "";
    const phone = (a.telefones || [])[0];
    const initial = esc((a.rede || a.nome || "?").trim()[0]);
    const head = `
      <div class="head" style="--ing-color:${esc(a.cor || "")}">
        <div class="logo">${initial}</div>
        <div class="grow">
          <div class="name">${esc(this._config.title || a.nome || st.attributes.friendly_name)}</div>
          <div class="sub">${esc([a.endereco, a.bairro].filter(Boolean).join(" · "))}</div>
        </div>
        <div class="actions">
          ${maps ? `<a class="icon-btn" href="${maps}" target="_blank" rel="noreferrer" title="Mapa"><ha-icon icon="mdi:map-marker-outline"></ha-icon></a>` : ""}
          ${phone ? `<a class="icon-btn" href="tel:${esc(phone.replace(/[^\d+]/g, ""))}" title="${esc(phone)}"><ha-icon icon="mdi:phone-outline"></ha-icon></a>` : ""}
          ${safeUrl(a.link) ? `<a class="icon-btn" href="${esc(a.link)}" target="_blank" rel="noreferrer" title="Abrir na Ingresso.com"><ha-icon icon="mdi:open-in-new"></ha-icon></a>` : ""}
          <button class="icon-btn ${this._loading ? "spin" : ""}" data-act="refresh" title="Atualizar"><ha-icon icon="mdi:refresh"></ha-icon></button>
        </div>
      </div>`;
    if (this._error) return head + `<div class="err">${esc(this._error)}</div>`;
    if (!s) return head + `<div class="empty">Carregando programação…</div>`;

    const status = this._statusHtml(s, now);
    const dates = (s.dates || []).slice(0, this._config.max_days);
    const dayChips = `<div class="chips">${dates
      .map((d) => `<button class="chip ${d.date === s.date ? "on" : ""}" data-act="date" data-v="${esc(d.date)}">${esc(dayLabel(d.date))}</button>`)
      .join("")}</div>`;
    const formats = [...new Set(s.movies.flatMap((m) => m.sessions.flatMap((x) => x.formats)))].sort();
    const fmtChips = formats.length > 1
      ? `<div class="chips">${formats
          .map((f) => `<button class="chip small ${this._format === f ? "on" : ""}" data-act="format" data-v="${esc(f)}">${esc(f)}</button>`)
          .join("")}</div>`
      : "";
    const movies = s.movies
      .map((m) => ({ ...m, sessions: m.sessions.filter((x) => !this._format || x.formats.includes(this._format)) }))
      .filter((m) => m.sessions.length);
    const list = movies.length
      ? `<div class="movies">${movies.map((m) => this._movieHtml(m, now)).join("")}</div>`
      : `<div class="empty">Sem sessões ${s.date === dates[0]?.date ? "hoje" : "neste dia"}${this._format ? ` em ${esc(this._format)}` : ""}.</div>`;
    return head + status + dayChips + fmtChips + list;
  }

  _statusHtml(s, now) {
    if (s.date !== (s.dates[0] || {}).date) return "";
    const all = s.movies.flatMap((m) => m.sessions.map((x) => ({ ...x, title: m.title })));
    const running = all.filter((x) => Date.parse(x.start) <= now && now < Date.parse(x.end));
    const next = all.filter((x) => Date.parse(x.start) > now).sort((a, b) => Date.parse(a.start) - Date.parse(b.start))[0];
    const parts = [];
    if (next) parts.push(`<ha-icon icon="mdi:clock-outline"></ha-icon><span>Próxima: <b>${esc(next.time)}</b> ${esc(next.title)} · ${esc(next.room)}</span>`);
    else parts.push(`<ha-icon icon="mdi:weather-night"></ha-icon><span>Sem mais sessões hoje</span>`);
    if (running.length) parts.push(`<span style="margin-left:auto;white-space:nowrap">${running.length} em exibição</span>`);
    return `<div class="status">${parts.join("")}</div>`;
  }

  _movieHtml(m, now) {
    const open = this._open.has(m.id);
    const meta = [hm(m.duration), (m.genres || []).slice(0, 3).join(", "), m.distributor].filter(Boolean).join(" · ");
    const rating = m.rating_label
      ? `<span class="rating" style="background:${esc(m.rating_color || "#666")};color:${inkFor(m.rating_color)}" title="${esc(m.rating)}">${esc(m.rating_label)}</span>`
      : "";
    const tags = [
      m.presale ? `<span class="tag presale">PRÉ-VENDA</span>` : "",
      safeUrl(m.trailer) ? `<a class="tag" href="${esc(m.trailer)}" target="_blank" rel="noreferrer"><ha-icon icon="mdi:play-circle-outline"></ha-icon>Trailer</a>` : "",
      safeUrl(m.url) ? `<a class="tag" href="${esc(m.url)}" target="_blank" rel="noreferrer"><ha-icon icon="mdi:information-outline"></ha-icon>Filme</a>` : "",
    ].join("");
    const sessions = m.sessions
      .map((x) => {
        const past = Date.parse(x.start) <= now;
        const cls = `session ${past ? "past" : ""} ${x.enabled === false ? "off" : ""}`;
        const inner = `<span class="t">${esc(x.time)}</span>${x.formats.length ? `<span class="f">${esc(x.formats.join(" "))}</span>` : ""}${x.price ? `<span class="p">${esc(money(x.price))}</span>` : ""}`;
        const title = esc([x.room, x.formats.join(" "), money(x.price), x.block_message].filter(Boolean).join(" · "));
        return safeUrl(x.url) && !past
          ? `<a class="${cls}" href="${esc(x.url)}" target="_blank" rel="noreferrer" title="${title} — comprar">${inner}</a>`
          : `<span class="${cls}" title="${title}">${inner}</span>`;
      })
      .join("");
    const details = open
      ? `<div class="details">${m.synopsis ? `${esc(m.synopsis)}<br>` : ""}${m.director ? `<b>Direção:</b> ${esc(m.director)}<br>` : ""}${m.cast ? `<b>Elenco:</b> ${esc(m.cast)}<br>` : ""}${m.original_title && m.original_title !== m.title ? `<b>Título original:</b> ${esc(m.original_title)}${m.year ? ` (${esc(m.year)})` : ""}<br>` : ""}${(m.rating_descriptors || []).length ? `<b>Classificação:</b> ${esc(m.rating)} — ${esc(m.rating_descriptors.join(", "))}` : ""}</div>`
      : "";
    return `
      <div class="movie">
        <img class="poster" src="${esc(safeUrl(m.poster))}" alt="" loading="lazy" data-act="toggle" data-v="${esc(m.id)}">
        <div class="grow">
          <div class="title"><h3 data-act="toggle" data-v="${esc(m.id)}">${esc(m.title)}</h3>${rating}</div>
          <div class="meta">${esc(meta)}</div>
          ${tags ? `<div class="tags">${tags}</div>` : ""}
          <div class="sessions">${sessions}</div>
          ${details}
        </div>
      </div>`;
  }

  _cityHtml(st) {
    const tabs = [
      ["em_breve", "Em breve"],
      ["em_cartaz", "Em cartaz na cidade"],
    ];
    const head = `
      <div class="head">
        <div class="logo" style="background:#1a73e8"><ha-icon icon="mdi:movie-roll"></ha-icon></div>
        <div class="grow">
          <div class="name">${esc(this._config.title || "Estreias e filmes em cartaz")}</div>
          <div class="sub">${esc(st.attributes.friendly_name || "")}</div>
        </div>
      </div>
      <div class="chips">${tabs
        .map(([k, l]) => `<button class="chip ${this._tab === k ? "on" : ""}" data-act="tab" data-v="${k}">${l}</button>`)
        .join("")}</div>`;
    if (this._error) return head + `<div class="err">${esc(this._error)}</div>`;
    if (!this._city) return head + `<div class="empty">Carregando…</div>`;
    const items = this._tab === "em_cartaz" ? this._city.now_playing : this._city.coming_soon;
    if (!items.length) return head + `<div class="empty">Nada por aqui.</div>`;
    return (
      head +
      `<div class="grid">${items
        .map((m) => {
          const badge = this._tab === "em_breve" && m.premiere ? `<span class="badge">${esc(dayLabel(m.premiere))}</span>` : "";
          const play = safeUrl(m.trailer)
            ? `<a class="play" href="${esc(m.trailer)}" target="_blank" rel="noreferrer" title="Trailer"><ha-icon icon="mdi:play"></ha-icon></a>`
            : "";
          const mm = [m.presale ? "Pré-venda" : "", (m.genres || []).slice(0, 2).join(", ")].filter(Boolean).join(" · ");
          return `<div class="item">
            <a href="${esc(safeUrl(m.url))}" target="_blank" rel="noreferrer"><img src="${esc(safeUrl(m.poster))}" alt="" loading="lazy"></a>
            ${badge}${play}
            <div class="tt">${esc(m.title)}</div>
            <div class="mm">${esc(mm)}</div>
          </div>`;
        })
        .join("")}</div>`
    );
  }
}

if (!customElements.get("ingresso-card")) {
  customElements.define("ingresso-card", IngressoCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "ingresso-card",
    name: "Ingresso.com",
    description: "Programação do cinema (sessões, formatos, preços, trailer e compra) ou estreias da cidade.",
    preview: false,
  });
}
