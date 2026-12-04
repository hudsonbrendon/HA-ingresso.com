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
  a.session:hover, button.session:hover { border-color: var(--primary-text-color); }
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


const STYLE2 = `
  .session { cursor: pointer; font: inherit; background: transparent; text-align: left; position: relative; overflow: hidden; }
  .session.sel { border-color: var(--primary-text-color); box-shadow: 0 0 0 1px var(--primary-text-color) inset; }
  .session .occ { position: absolute; left: 0; bottom: 0; height: 3px; background: #43a047; }
  .session.full .occ { background: #e53935; }
  .session .lot { font-size: 9.5px; font-weight: 700; color: #e53935; letter-spacing: .03em; }
  button.tag { border: 0; cursor: pointer; font: inherit; font-size: 11px; font-weight: 600; }
  .tag.on { background: rgba(255, 179, 0, .2); color: #b77900; }
  .panel { margin-top: 10px; border: 1px solid var(--divider-color); border-radius: 12px; padding: 12px; }
  .panel-h { display: flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 600; color: var(--primary-text-color); }
  .panel-h .x { margin-left: auto; }
  .bar { height: 8px; border-radius: 99px; background: var(--secondary-background-color); overflow: hidden; margin: 10px 0 4px; }
  .bar > i { display: block; height: 100%; background: #43a047; }
  .bar.full > i { background: #e53935; }
  .muted { font-size: 12px; color: var(--secondary-text-color); }
  .tickets { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; margin-top: 10px; font-size: 12.5px; color: var(--primary-text-color); }
  .tickets span:nth-child(2n) { font-weight: 600; text-align: right; }
  .seatmap { margin-top: 12px; overflow-x: auto; padding-bottom: 4px; }
  .screen { height: 4px; border-radius: 4px; background: var(--divider-color); margin: 0 auto 8px; width: 70%; }
  .srow { display: grid; gap: 2px; margin-bottom: 2px; justify-content: center; }
  .seat { width: 9px; height: 9px; border-radius: 2.5px; border: 1px solid var(--secondary-text-color); box-sizing: border-box; }
  .seat.taken { background: var(--secondary-text-color); opacity: .45; border-color: transparent; }
  .seat.acc { border-color: #1e88e5; }
  .seat.acc.taken { background: #1e88e5; }
  .legend { display: flex; gap: 12px; margin-top: 6px; font-size: 11px; color: var(--secondary-text-color); align-items: center; flex-wrap: wrap; }
  .legend .seat { display: inline-block; vertical-align: middle; margin-right: 4px; }
  .buy { display: inline-flex; align-items: center; gap: 6px; margin-top: 12px; padding: 8px 14px; border-radius: 10px; text-decoration: none;
    background: var(--primary-text-color); color: var(--card-background-color, #fff); font-size: 13px; font-weight: 600; }
  .cmp { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; }
  .cmp-row .n { font-size: 13px; font-weight: 600; color: var(--primary-text-color); display: flex; gap: 6px; align-items: center; }
  .pill { font-size: 10.5px; font-weight: 700; padding: 1px 6px; border-radius: 6px; background: rgba(67,160,71,.15); color: #2e7d32; }
  .pill.blue { background: rgba(30,136,229,.14); color: #1565c0; }
  .item .mark { position: absolute; top: 6px; right: 6px; width: 28px; height: 28px; border-radius: 50%; border: 0; cursor: pointer;
    background: rgba(0,0,0,.6); color: #fff; display: grid; place-items: center; --mdc-icon-size: 16px; }
  .item .mark.on { background: #ffb300; color: #1c1c1c; }
  .item .poster-wrap { position: relative; }
  .item .poster-wrap .play { top: auto; bottom: 6px; }
  .wl-add { display: flex; gap: 8px; margin-top: 14px; }
  .wl-add input { flex: 1; min-width: 0; padding: 9px 12px; border-radius: 10px; border: 1px solid var(--divider-color); font: inherit; font-size: 13.5px;
    background: transparent; color: var(--primary-text-color); }
  .wl { margin-top: 8px; }
  .wl-row { display: flex; gap: 10px; align-items: flex-start; padding: 12px 0; border-top: 1px solid var(--divider-color); }
  .wl-row:first-child { border-top: 0; }
  .wl-row img:not([src]) { visibility: visible; }
  .wl-row img { width: 44px; height: 64px; border-radius: 7px; object-fit: cover; background: var(--secondary-background-color); flex: none; }
  .wl-row .tt { font-size: 14px; font-weight: 600; color: var(--primary-text-color); }
  .wl-row.done .tt { text-decoration: line-through; opacity: .55; }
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
    this._panel = null; // {kind: "session"|"compare", key, movie, data, error}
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
      this.shadowRoot.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" && ev.target.matches("input[data-act=wl-input]")) this._bg(this._addFromInput(ev.target));
      });
    }
    const stamp = st && st.last_updated;
    const wl = this._watchEntity;
    const wlStamp = wl && wl.last_updated;
    if (stamp !== this._stamp) {
      this._stamp = stamp;
      this._bg(this._load());
    } else if (wlStamp !== this._wlStamp) {
      this._wlStamp = wlStamp;
      if (this._tab === "lista") this._bg(this._loadWatchlist());
      else this._render();
    }
    this._wlStamp = wlStamp;
  }

  get _isTheater() {
    const st = this._hass.states[this._config.entity];
    return !!(st && st.attributes.theater_id);
  }

  get _watchEntity() {
    return Object.values(this._hass?.states || {}).find((s) => s.attributes?.ingresso_watchlist);
  }

  _watched(id) {
    return (this._watchEntity?.attributes.movie_ids || []).includes(id);
  }

  async _call(service, data, domain = "ingresso", target) {
    const r = await this._hass.callWS({
      type: "call_service",
      domain,
      service,
      service_data: data,
      ...(target ? { target } : {}),
      return_response: true,
    });
    return r.response;
  }

  // Ação disparada sem esperar: o erro aparece no card em vez de sumir.
  _bg(promise) {
    Promise.resolve(promise).catch((e) => {
      this._error = e?.message || String(e);
      this._loading = false;
      this._render();
    });
  }

  async _do(domain, service, data) {
    return this._hass.callService(domain, service, data);
  }

  async _load() {
    this._error = null;
    const t = new Date();
    const todayIso = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    if (this._date && this._date < todayIso) this._date = null;
    try {
      if (this._isTheater) {
        this._schedule = await this._call("get_schedule", { entity_id: this._config.entity, ...(this._date ? { date: this._date } : {}) });
        this._date = this._schedule.date;
      } else {
        this._city = await this._call("get_movies", { entity_id: this._config.entity });
        if (this._tab === "lista") await this._loadWatchlist(false);
      }
    } catch (e) {
      this._error = e.message || String(e);
    }
    this._loading = false;
    this._render();
  }

  async _loadWatchlist(render = true) {
    const wl = this._watchEntity;
    if (!wl) return;
    try {
      const r = await this._call("get_items", {}, "todo", { entity_id: wl.entity_id });
      this._wlItems = (r[wl.entity_id] || {}).items || [];
    } catch (e) {
      this._error = e.message || String(e);
    }
    if (render) this._render();
  }

  async _openPanel(kind, key, movie, loader) {
    if (this._panel && this._panel.kind === kind && this._panel.key === key) {
      this._panel = null;
      return this._render();
    }
    this._panel = { kind, key, movie, data: null };
    this._render();
    try {
      this._panel.data = await loader();
    } catch (e) {
      if (this._panel) this._panel.error = e.message || String(e);
    }
    this._render();
  }

  async _toggleWatch(id, title) {
    try {
      if (this._watched(id)) await this._do("ingresso", "unwatch", { movie: id });
      else await this._call("watch", { movie: id || title });
    } catch (e) {
      this._error = e.message || String(e);
      this._render();
    }
  }

  async _addFromInput(input) {
    const v = input.value.trim();
    if (!v) return;
    input.value = "";
    await this._call("watch", { movie: v });
    await this._loadWatchlist();
  }

  _onClick(ev) {
    const el = ev.target.closest("[data-act]");
    if (!el) return;
    const { act, v, m } = el.dataset;
    if (act === "date") {
      this._date = v;
      this._format = null;
      this._panel = null;
      this._bg(this._load());
    } else if (act === "format") {
      this._format = this._format === v ? null : v;
      this._render();
    } else if (act === "toggle") {
      this._open.has(v) ? this._open.delete(v) : this._open.add(v);
      this._render();
    } else if (act === "tab") {
      this._tab = v;
      if (v === "lista") this._bg(this._loadWatchlist());
      else this._render();
    } else if (act === "session") {
      this._bg(this._openPanel("session", v, m, () => this._call("get_session", { session_id: v })));
    } else if (act === "compare") {
      this._bg(this._openPanel("compare", v, v, () => this._call("compare", { movie: v })));
    } else if (act === "close") {
      this._panel = null;
      this._render();
    } else if (act === "watch") {
      ev.preventDefault();
      this._bg(this._toggleWatch(v, el.dataset.t));
    } else if (act === "wl-add") {
      this._bg(this._addFromInput(this.shadowRoot.querySelector("input[data-act=wl-input]")));
    } else if (act === "wl-done") {
      const done = el.dataset.s !== "completed";
      this._bg(this._do("todo", "update_item", { entity_id: this._watchEntity.entity_id, item: v, status: done ? "completed" : "needs_action" }).then(() => this._loadWatchlist()));
    } else if (act === "wl-del") {
      this._bg(this._do("todo", "remove_item", { entity_id: this._watchEntity.entity_id, item: v }).then(() => this._loadWatchlist()));
    } else if (act === "refresh") {
      const st = this._hass.entities?.[this._config.entity];
      const btn = Object.values(this._hass.entities || {}).find(
        (e) => e.device_id && st && e.device_id === st.device_id && e.entity_id.startsWith("button.")
      );
      this._loading = true;
      this._render();
      this._bg(btn ? this._hass.callService("button", "press", { entity_id: btn.entity_id }) : this._load());
      setTimeout(() => this._loading && this._bg(this._load()), 8000);
    }
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const st = this._hass.states[this._config.entity];
    let body;
    if (!st) body = `<div class="err">Entidade ${esc(this._config.entity)} não encontrada</div>`;
    else body = this._isTheater ? this._theaterHtml(st) : this._cityHtml(st);
    if (!this._root) {
      this.shadowRoot.innerHTML = `<style>${STYLE}${STYLE2}</style><ha-card><div id="root"></div></ha-card>`;
      this._root = this.shadowRoot.getElementById("root");
    }
    const keep = this._root.querySelector(".chips")?.scrollLeft;
    const typed = this._root.querySelector("input[data-act=wl-input]")?.value;
    this._root.innerHTML = body;
    if (keep) this._root.querySelector(".chips").scrollLeft = keep;
    if (typed) this._root.querySelector("input[data-act=wl-input]").value = typed;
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
    const formats = [...new Set(s.movies.flatMap((m) => m.sessions.flatMap((x) => x.formats)))].sort((a, b) => a.localeCompare(b));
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
    if (next) {
      const occ = next.occupancy ? ` · ${next.occupancy.free} livres` : "";
      parts.push(`<ha-icon icon="mdi:clock-outline"></ha-icon><span>Próxima: <b>${esc(next.time)}</b> ${esc(next.title)} · ${esc(next.room)}${esc(occ)}</span>`);
    } else parts.push(`<ha-icon icon="mdi:weather-night"></ha-icon><span>Sem mais sessões hoje</span>`);
    if (running.length) parts.push(`<span style="margin-left:auto;white-space:nowrap">${running.length} em exibição</span>`);
    return `<div class="status">${parts.join("")}</div>`;
  }

  _sessionChip(x, m, now) {
    const past = Date.parse(x.start) <= now;
    const occ = x.occupancy;
    const full = occ && occ.pct >= 80;
    const sel = this._panel?.kind === "session" && this._panel.key === x.id;
    const cls = `session ${past ? "past" : ""} ${x.enabled === false ? "off" : ""} ${full ? "full" : ""} ${sel ? "sel" : ""}`;
    const title = [x.room, x.formats.join(" "), money(x.price), x.half_price ? `meia ${money(x.half_price)}` : "", occ ? `${occ.free} livres de ${occ.total}` : "", x.block_message]
      .filter(Boolean).join(" · ");
    return `<button class="${cls}" data-act="session" data-v="${esc(x.id)}" data-m="${esc(m.id)}" title="${esc(title)}">
      <span class="t">${esc(x.time)}</span>${x.formats.length ? `<span class="f">${esc(x.formats.join(" "))}</span>` : ""}${x.price ? `<span class="p">${esc(money(x.price))}</span>` : ""}${full ? `<span class="lot">LOTANDO</span>` : ""}
      ${occ ? `<i class="occ" style="width:${Math.max(4, occ.pct)}%"></i>` : ""}
    </button>`;
  }

  _sessionPanel() {
    const p = this._panel;
    const close = `<button class="icon-btn x" data-act="close" title="Fechar"><ha-icon icon="mdi:close"></ha-icon></button>`;
    if (p.error) return `<div class="panel"><div class="panel-h">Sessão${close}</div><div class="err">${esc(p.error)}</div></div>`;
    if (!p.data) return `<div class="panel"><div class="panel-h">Carregando sessão…${close}</div></div>`;
    const { session: x, occupancy: o, tickets } = p.data;
    const head = `<div class="panel-h"><ha-icon icon="mdi:seat"></ha-icon>${esc(dayLabel(x.start.slice(0, 10)))} ${esc(x.time)} · ${esc(x.room)}${x.formats.length ? ` · ${esc(x.formats.join(" "))}` : ""}${close}</div>`;
    const occ = o
      ? `<div class="bar ${o.pct >= 80 ? "full" : ""}"><i style="width:${o.pct}%"></i></div>
         <div class="muted">${o.free} livres de ${o.total} · ${o.pct}% ocupado${o.accessible_free ? ` · ${o.accessible_free} acessíveis livres` : ""}</div>`
      : `<div class="muted" style="margin-top:8px">Mapa de assentos indisponível para esta sessão.</div>`;
    const tk = (tickets || []).length
      ? `<div class="tickets">${tickets.map((t) => `<span>${esc(t.name)}</span><span>${esc(money(t.total))}</span>`).join("")}</div>
         <div class="muted" style="margin-top:4px">Valores com taxa de serviço${tickets[0].service ? ` (${esc(money(tickets[0].service))} na inteira)` : ""}.</div>`
      : "";
    let map = "";
    if (o && o.map) {
      const minC = Math.min(...o.map.flatMap((row) => row.map((s) => s[0] || 0)));
      const cols = Math.max(...o.map.flatMap((row) => row.map((s) => s[0] || 0))) - minC + 1;
      const rows = o.map
        .map((row) => {
          const cells = row
            .map(([c, label, free, type]) => `<span class="seat ${free ? "" : "taken"} ${"DM".includes(type) ? "acc" : ""}" style="grid-column:${(c || 0) - minC + 1}" title="${esc(label)}${free ? " · livre" : " · ocupado"}"></span>`)
            .join("");
          return `<div class="srow" style="grid-template-columns:repeat(${cols},9px)">${cells}</div>`;
        })
        .join("");
      const bottom = o.screen === "bottom";
      map = `<div class="seatmap">${bottom ? "" : `<div class="screen"></div>`}${rows}${bottom ? `<div class="screen" style="margin:8px auto 0"></div>` : ""}</div>
        <div class="legend"><span><i class="seat"></i>livre</span><span><i class="seat taken"></i>ocupado</span><span><i class="seat acc"></i>acessível</span><span>━ tela</span></div>`;
    }
    const buy = safeUrl(x.url) ? `<a class="buy" href="${esc(x.url)}" target="_blank" rel="noreferrer"><ha-icon icon="mdi:ticket"></ha-icon>Comprar</a>` : "";
    return `<div class="panel">${head}${occ}${tk}${map}${buy}</div>`;
  }

  _comparePanel() {
    const p = this._panel;
    const close = `<button class="icon-btn x" data-act="close" title="Fechar"><ha-icon icon="mdi:close"></ha-icon></button>`;
    if (p.error) return `<div class="panel"><div class="panel-h">Comparar cinemas${close}</div><div class="err">${esc(p.error)}</div></div>`;
    if (!p.data) return `<div class="panel"><div class="panel-h">Comparando cinemas…${close}</div></div>`;
    const d = p.data;
    const rows = d.theaters.length
      ? d.theaters
          .map((t) => {
            const cheapest = d.cheapest && t.theater.nome === d.cheapest.theater;
            const earliest = d.earliest && t.theater.nome === d.earliest.theater;
            const chips = t.sessions.slice(0, 8)
              .map((x) => `<a class="session" href="${esc(safeUrl(x.url))}" target="_blank" rel="noreferrer" title="${esc([x.room, money(x.price)].join(" · "))}"><span class="t">${esc(x.time)}</span><span class="f">${esc([dayLabel(x.start.slice(0, 10)), ...x.formats].join(" "))}</span>${x.price ? `<span class="p">${esc(money(x.price))}</span>` : ""}</a>`)
              .join("");
            return `<div class="cmp-row"><div class="n">${esc(t.theater.nome)}${earliest ? `<span class="pill blue">MAIS CEDO</span>` : ""}${cheapest ? `<span class="pill">MAIS BARATO</span>` : ""}<span class="muted" style="margin-left:auto">a partir de ${esc(money(t.cheapest))}</span></div><div class="sessions">${chips}</div></div>`;
          })
          .join("")
      : `<div class="muted" style="margin-top:8px">Nenhum cinema seu tem sessão desse filme nos próximos 7 dias.</div>`;
    return `<div class="panel"><div class="panel-h"><ha-icon icon="mdi:compare-horizontal"></ha-icon>${esc(d.movie.title)} nos seus cinemas${close}</div><div class="cmp">${rows}</div></div>`;
  }

  _movieHtml(m, now) {
    const open = this._open.has(m.id);
    const meta = [hm(m.duration), (m.genres || []).slice(0, 3).join(", "), m.distributor].filter(Boolean).join(" · ");
    const rating = m.rating_label
      ? `<span class="rating" style="background:${esc(m.rating_color || "#666")};color:${inkFor(m.rating_color)}" title="${esc(m.rating)}">${esc(m.rating_label)}</span>`
      : "";
    const watched = this._watched(m.id);
    const tags = [
      m.presale ? `<span class="tag presale">PRÉ-VENDA</span>` : "",
      safeUrl(m.trailer) ? `<a class="tag" href="${esc(m.trailer)}" target="_blank" rel="noreferrer"><ha-icon icon="mdi:play-circle-outline"></ha-icon>Trailer</a>` : "",
      safeUrl(m.url) ? `<a class="tag" href="${esc(m.url)}" target="_blank" rel="noreferrer"><ha-icon icon="mdi:information-outline"></ha-icon>Filme</a>` : "",
      `<button class="tag" data-act="compare" data-v="${esc(m.id)}"><ha-icon icon="mdi:compare-horizontal"></ha-icon>Comparar</button>`,
      this._watchEntity ? `<button class="tag ${watched ? "on" : ""}" data-act="watch" data-v="${esc(m.id)}" data-t="${esc(m.title)}"><ha-icon icon="${watched ? "mdi:star" : "mdi:star-outline"}"></ha-icon>${watched ? "Na lista" : "Acompanhar"}</button>` : "",
    ].join("");
    const sessions = m.sessions.map((x) => this._sessionChip(x, m, now)).join("");
    const details = open
      ? `<div class="details">${m.synopsis ? `${esc(m.synopsis)}<br>` : ""}${m.director ? `<b>Direção:</b> ${esc(m.director)}<br>` : ""}${m.cast ? `<b>Elenco:</b> ${esc(m.cast)}<br>` : ""}${m.original_title && m.original_title !== m.title ? `<b>Título original:</b> ${esc(m.original_title)}${m.year ? ` (${esc(m.year)})` : ""}<br>` : ""}${(m.rating_descriptors || []).length ? `<b>Classificação:</b> ${esc(m.rating)} — ${esc(m.rating_descriptors.join(", "))}` : ""}</div>`
      : "";
    let panel = "";
    if (this._panel && this._panel.kind === "session" && this._panel.movie === m.id) panel = this._sessionPanel();
    if (this._panel && this._panel.kind === "compare" && this._panel.key === m.id) panel = this._comparePanel();
    return `
      <div class="movie">
        <img class="poster" src="${esc(safeUrl(m.poster))}" alt="" loading="lazy" data-act="toggle" data-v="${esc(m.id)}">
        <div class="grow">
          <div class="title"><h3 data-act="toggle" data-v="${esc(m.id)}">${esc(m.title)}</h3>${rating}</div>
          <div class="meta">${esc(meta)}</div>
          ${tags ? `<div class="tags">${tags}</div>` : ""}
          <div class="sessions">${sessions}</div>
          ${details}${panel}
        </div>
      </div>`;
  }

  _cityHtml(st) {
    const tabs = [
      ["em_breve", "Em breve"],
      ["em_cartaz", "Em cartaz na cidade"],
      ...(this._watchEntity ? [["lista", `Minha lista${this._watchEntity.state > 0 ? ` (${this._watchEntity.state})` : ""}`]] : []),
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
        .map(([k, l]) => `<button class="chip ${this._tab === k ? "on" : ""}" data-act="tab" data-v="${k}">${esc(l)}</button>`)
        .join("")}</div>`;
    if (this._error) return head + `<div class="err">${esc(this._error)}</div>`;
    if (!this._city) return head + `<div class="empty">Carregando…</div>`;
    if (this._tab === "lista") return head + this._watchlistHtml();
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
          const on = this._watched(m.id);
          const mark = this._watchEntity
            ? `<button class="mark ${on ? "on" : ""}" data-act="watch" data-v="${esc(m.id)}" data-t="${esc(m.title)}" title="${on ? "Tirar da lista" : "Acompanhar (aviso de pré-venda/estreia)"}"><ha-icon icon="${on ? "mdi:star" : "mdi:star-outline"}"></ha-icon></button>`
            : "";
          const mm = [m.presale ? "Pré-venda" : "", (m.genres || []).slice(0, 2).join(", ")].filter(Boolean).join(" · ");
          return `<div class="item">
            <div class="poster-wrap"><a href="${esc(safeUrl(m.url))}" target="_blank" rel="noreferrer"><img src="${esc(safeUrl(m.poster))}" alt="" loading="lazy"></a>${badge}${mark}${play}</div>
            <div class="tt">${esc(m.title)}</div>
            <div class="mm">${esc(mm)}</div>
          </div>`;
        })
        .join("")}</div>`
    );
  }

  _watchlistHtml() {
    const add = `<div class="wl-add"><input data-act="wl-input" placeholder="Filme pra acompanhar — ex.: Avatar 4 (D-BOX)"><button class="chip on" data-act="wl-add">Adicionar</button></div>`;
    const items = this._wlItems;
    if (!items) return add + `<div class="empty">Carregando…</div>`;
    if (!items.length) return add + `<div class="empty">Lista vazia. Marque a estrela nos pôsteres ou digite um filme acima — avisamos pré-venda, estreia e sessões.</div>`;
    const known = [...(this._city.coming_soon || []), ...(this._city.now_playing || [])];
    const norm = (t) => (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s*\([^)]*\)\s*$/, "").trim();
    return add + `<div class="wl">${items
      .map((i) => {
        const movie = known.find((k) => norm(k.title) === norm(i.summary));
        const done = i.status === "completed";
        return `<div class="wl-row ${done ? "done" : ""}">
          ${safeUrl(movie?.poster) ? `<img src="${esc(movie.poster)}" alt="" loading="lazy">` : `<img alt="">`}
          <div class="grow"><div class="tt">${esc(i.summary)}</div><div class="muted">${esc(i.description || "")}</div></div>
          <button class="icon-btn" data-act="wl-done" data-v="${esc(i.uid)}" data-s="${esc(i.status)}" title="${done ? "Marcar como não visto" : "Já vi"}"><ha-icon icon="${done ? "mdi:checkbox-marked-circle" : "mdi:checkbox-blank-circle-outline"}"></ha-icon></button>
          <button class="icon-btn" data-act="wl-del" data-v="${esc(i.uid)}" title="Remover"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
        </div>`;
      })
      .join("")}</div>`;
  }
}

if (!customElements.get("ingresso-card")) {
  customElements.define("ingresso-card", IngressoCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "ingresso-card",
    name: "Ingresso.com",
    description: "Programação do cinema (sessões, lotação, mapa de assentos, inteira/meia, trailer, comparação e compra) ou estreias e lista de interesse.",
    preview: false,
  });
}
