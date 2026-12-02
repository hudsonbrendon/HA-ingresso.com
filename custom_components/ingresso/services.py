"""Ações com resposta: programação de um dia e filmes da cidade (usadas pelo card)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import COMING_SOON_DAYS, CONF_CITY_ID, DOMAIN
from .coordinator import IngressoConfigEntry, IngressoCoordinator
from .logic import day_label, match_movie, session_out, theater_summary
from .watchlist import Watchlist

TARGET = {
    vol.Optional("entity_id"): cv.entity_id,
    vol.Optional("config_entry_id"): cv.string,
}
SCHEDULE_SCHEMA = vol.Schema(
    {**TARGET, vol.Optional("date"): cv.date, vol.Optional("movie"): cv.string}
)
MOVIES_SCHEMA = vol.Schema(
    {
        **TARGET,
        vol.Optional("days", default=COMING_SOON_DAYS): vol.All(int, vol.Range(1, 730)),
    }
)


def _entry(hass: HomeAssistant, call: ServiceCall) -> IngressoConfigEntry | None:
    entry_id = call.data.get("config_entry_id")
    if entity_id := call.data.get("entity_id"):
        reg = er.async_get(hass).async_get(entity_id)
        if reg is None or reg.platform != DOMAIN:
            raise ServiceValidationError(
                f"{entity_id} não é uma entidade da Ingresso.com"
            )
        entry_id = reg.config_entry_id
    loaded = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    if entry_id:
        entry = next((e for e in loaded if e.entry_id == entry_id), None)
        if entry is None:
            raise ServiceValidationError("Cinema não encontrado ou não carregado")
        return entry
    if len(loaded) == 1:
        return loaded[0]
    return None


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> IngressoCoordinator:
    entry = _entry(hass, call)
    if entry is None:
        raise ServiceValidationError("Informe entity_id ou config_entry_id do cinema")
    return entry.runtime_data


async def _get_schedule(call: ServiceCall) -> dict[str, Any]:
    data = _coordinator(call.hass, call).data
    now = dt_util.now()
    today = now.date()
    day = call.data.get("date") or today
    query = (call.data.get("movie") or "").casefold()
    by_movie: dict[str, list[dict[str, Any]]] = {}
    for s in data.on_day(day.isoformat()):
        if (
            query
            and query not in (s["title"] or "").casefold()
            and query != s["movie_id"]
        ):
            continue
        by_movie.setdefault(s["movie_id"], []).append(
            {**session_out(s), "past": s["start"] <= now}
        )
    movies = [
        {**data.movies[mid], "sessions": sessions} for mid, sessions in by_movie.items()
    ]
    movies.sort(key=lambda m: m["title"] or "")
    return {
        "theater": theater_summary(data.theater),
        "date": day.isoformat(),
        "label": day_label(day, today),
        "dates": [
            {**x, "label": day_label(dt_util.parse_date(x["date"]), today)}
            for x in data.dates
            if x["date"] >= today.isoformat()
        ],
        "movies": movies,
    }


async def _get_movies(call: ServiceCall) -> dict[str, Any]:
    hass = call.hass
    entry = _entry(hass, call)
    owners = [
        e.runtime_data
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
        and e.runtime_data.city_owner
        and (entry is None or e.data[CONF_CITY_ID] == entry.data[CONF_CITY_ID])
    ]
    if not owners:
        raise ServiceValidationError("Nenhum cinema configurado")
    data = owners[0].data
    limit = (dt_util.now().date() + timedelta(days=call.data["days"])).isoformat()
    return {
        "now_playing": data.now_playing_city,
        "coming_soon": [m for m in data.coming_soon if m["premiere"] <= limit],
    }


COMPARE_SCHEMA = vol.Schema(
    {
        vol.Required("movie"): cv.string,
        vol.Optional("date"): cv.date,
        vol.Optional("days", default=7): vol.All(int, vol.Range(1, 30)),
    }
)
SESSION_SCHEMA = vol.Schema(
    {
        vol.Required("session_id"): cv.string,
        vol.Optional("seat_map", default=True): bool,
    }
)
WATCH_SCHEMA = vol.Schema(
    {vol.Required("movie"): cv.string, vol.Optional("format"): cv.string}
)
UNWATCH_SCHEMA = vol.Schema({vol.Required("movie"): cv.string})
SUMMARY_SCHEMA = vol.Schema(TARGET)


def _loaded(hass: HomeAssistant) -> list[IngressoCoordinator]:
    return [
        e.runtime_data
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED and e.runtime_data.data
    ]


def _hm(dt: Any) -> str:
    return f"{dt:%H}h" if dt.minute == 0 else f"{dt:%H}h{dt:%M}"


def _money(v: float) -> str:
    return f"R$ {v:.2f}".replace(".", ",")


async def _compare(call: ServiceCall) -> dict[str, Any]:
    wl: Watchlist = call.hass.data[DOMAIN]
    movie = match_movie(call.data["movie"], wl.known_movies())
    if movie is None:
        raise ServiceValidationError(f"Filme não encontrado: {call.data['movie']}")
    now = dt_util.now()
    start = call.data.get("date") or now.date()
    end = (start + timedelta(days=call.data["days"])).isoformat()
    theaters, every = [], []
    for c in _loaded(call.hass):
        sessions = [
            s
            for s in c.data.sessions
            if s["movie_id"] == movie["id"]
            and s["start"] > now
            and start.isoformat() <= s["start"].date().isoformat() < end
        ]
        if sessions:
            every += [(s, c.data.theater.get("name")) for s in sessions]
            theaters.append(
                {
                    "theater": theater_summary(c.data.theater),
                    "sessions": [session_out(s) for s in sessions],
                    "cheapest": min(
                        (s["price"] for s in sessions if s["price"]), default=None
                    ),
                }
            )
    theaters.sort(key=lambda t: t["sessions"][0]["start"])
    priced = [x for x in every if x[0]["price"]]
    pick = lambda x: x and {**session_out(x[0]), "theater": x[1]}  # noqa: E731
    return {
        "movie": movie,
        "theaters": theaters,
        "earliest": pick(min(every, key=lambda x: x[0]["start"], default=None)),
        "cheapest": pick(min(priced, key=lambda x: x[0]["price"], default=None)),
    }


async def _get_session(call: ServiceCall) -> dict[str, Any]:
    sid = call.data["session_id"]
    for c in _loaded(call.hass):
        session = next((s for s in c.data.sessions if s["id"] == sid), None)
        if session:
            booking = await c.booking(session, with_map=call.data["seat_map"])
            return {
                "session": session_out(session),
                "movie": c.data.movies.get(session["movie_id"]),
                "theater": theater_summary(c.data.theater),
                **booking,
            }
    raise ServiceValidationError(f"Sessão {sid} não está na programação carregada")


async def _watch(call: ServiceCall) -> dict[str, Any]:
    wl: Watchlist = call.hass.data[DOMAIN]
    movie = match_movie(call.data["movie"], wl.known_movies())
    fmt = (call.data.get("format") or "").strip().upper() or None
    item = wl.add(
        movie["title"] if movie else call.data["movie"], movie and movie["id"], fmt
    )
    return {**item, "status_text": wl.describe(item)}


async def _unwatch(call: ServiceCall) -> None:
    wl: Watchlist = call.hass.data[DOMAIN]
    item = wl.find(call.data["movie"]) or (
        (m := match_movie(call.data["movie"], wl.known_movies())) and wl.find(m["id"])
    )
    if item is None:
        raise ServiceValidationError(f"{call.data['movie']} não está na lista")
    wl.remove([item["uid"]])


def _theater_phrase(c: IngressoCoordinator, now: Any) -> str:
    name = c.data.theater.get("name")
    today = [s for s in c.data.upcoming(now) if s["start"].date() == now.date()]
    if not today:
        return f"No {name} não tem mais sessão hoje."
    by_movie: dict[str, list[str]] = {}
    for s in today:
        by_movie.setdefault(s["title"], []).append(_hm(s["start"]))
    films = "; ".join(
        f"{t} às {', '.join(h[:3])}" for t, h in list(by_movie.items())[:6]
    )
    cheap = min((s["price"] for s in today if s["price"]), default=None)
    return f"No {name} hoje: {films}." + (
        f" A partir de {_money(cheap)}." if cheap else ""
    )


async def _summary(call: ServiceCall) -> dict[str, Any]:
    """Frases prontas pra falar (Alexa) ou notificar."""
    hass = call.hass
    now = dt_util.now()
    entry = _entry(hass, call) if call.data else None
    if entry is not None:
        return {"texto": _theater_phrase(entry.runtime_data, now)}
    coords = _loaded(hass)
    today = [
        (s, c.data.theater.get("name"))
        for c in coords
        for s in c.data.upcoming(now)
        if s["start"].date() == now.date()
    ]
    if not today:
        return {"texto": "Não tem mais sessão hoje nos seus cinemas."}
    titles = sorted({s["title"] for s, _ in today})
    nxt = min(today, key=lambda x: x[0]["start"])
    parts = [
        f"Hoje tem {len(titles)} filmes nos seus cinemas: {', '.join(titles[:8])}.",
        f"A próxima sessão é {nxt[0]['title']} às {_hm(nxt[0]['start'])} no {nxt[1]}.",
    ]
    if priced := [x for x in today if x[0]["price"]]:
        cheap = min(priced, key=lambda x: x[0]["price"])
        parts.append(
            f"A mais barata é {_money(cheap[0]['price'])}, {cheap[0]['title']} no {cheap[1]}."
        )
    wl: Watchlist = hass.data[DOMAIN]
    for item in [i for i in wl.items if i["status"] == "needs_action"][:3]:
        st = wl.status(item)
        if st["theaters"] and st["theaters"][0]["day"] == now.date().isoformat():
            t = st["theaters"][0]
            parts.append(
                f"Da sua lista, {item['summary']} passa às {t['time'].replace(':', 'h')} no {t['theater']}."
            )
    return {"texto": " ".join(parts)}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Registra as ações."""
    hass.services.async_register(
        DOMAIN, "get_schedule", _get_schedule, SCHEDULE_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "get_movies", _get_movies, MOVIES_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "compare", _compare, COMPARE_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "get_session", _get_session, SESSION_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "get_summary", _summary, SUMMARY_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "watch", _watch, WATCH_SCHEMA, SupportsResponse.OPTIONAL
    )
    hass.services.async_register(DOMAIN, "unwatch", _unwatch, UNWATCH_SCHEMA)
