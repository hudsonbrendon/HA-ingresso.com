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
from .logic import day_label, session_out, theater_summary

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


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Registra as ações."""
    hass.services.async_register(
        DOMAIN, "get_schedule", _get_schedule, SCHEDULE_SCHEMA, SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "get_movies", _get_movies, MOVIES_SCHEMA, SupportsResponse.ONLY
    )
