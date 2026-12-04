"""Integração Ingresso.com: programação, sessões, preços e estreias dos cinemas."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import IngressoApiClient
from .const import (
    CARD_FILE,
    CONF_CITY_ID,
    CONF_PARTNERSHIP,
    CONF_SCAN_INTERVAL,
    CONF_THEATER,
    DEFAULT_PARTNERSHIP,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
    STATIC_URL,
)
from .coordinator import IngressoConfigEntry, IngressoCoordinator
from .services import async_setup_services
from .watchlist import Watchlist

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.SENSOR,
    Platform.TODO,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Ações e card do Lovelace (servido pela própria integração)."""
    hass.data[DOMAIN] = watchlist = Watchlist(hass)
    await watchlist.async_load()
    async_setup_services(hass)
    version = (await async_get_integration(hass, DOMAIN)).version
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    add_extra_js_url(hass, f"{STATIC_URL}/{CARD_FILE}?v={version}")
    return True


def _is_city_owner(hass: HomeAssistant, entry: IngressoConfigEntry) -> bool:
    """A cidade (estreias, em cartaz na cidade) fica com a entrada mais antiga dela.

    ponytail: se a dona for removida, as outras só assumem no próximo reload/restart.
    """
    city = (entry.data[CONF_CITY_ID], entry.data.get(CONF_PARTNERSHIP))
    siblings = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if (e.data.get(CONF_CITY_ID), e.data.get(CONF_PARTNERSHIP)) == city
        and not e.disabled_by
    ]
    return min(siblings, key=lambda e: e.entry_id).entry_id == entry.entry_id


async def async_setup_entry(hass: HomeAssistant, entry: IngressoConfigEntry) -> bool:
    """Configura um cinema."""
    client = IngressoApiClient(
        async_get_clientsession(hass),
        entry.data.get(CONF_PARTNERSHIP, DEFAULT_PARTNERSHIP),
    )
    coordinator = IngressoCoordinator(hass, entry, client, _is_city_owner(hass, entry))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Próxima sessão / em andamento / restantes dependem do relógio, não da API.
    entry.async_on_unload(
        async_track_time_interval(
            hass,
            callback(lambda _now: coordinator.async_update_listeners()),
            timedelta(minutes=1),
        )
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    entry.async_on_unload(coordinator.async_add_listener(hass.data[DOMAIN].async_check))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: IngressoConfigEntry
) -> None:
    """Também dispara quando o coordenador corrige o ID do cinema: só ajusta o intervalo."""
    if entry.state is ConfigEntryState.LOADED:
        entry.runtime_data.update_interval = timedelta(
            minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )


async def async_unload_entry(hass: HomeAssistant, entry: IngressoConfigEntry) -> bool:
    """Descarrega um cinema."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: IngressoConfigEntry) -> bool:
    """v1 (sensor único) → v2: unique_id estável na entrada e no sensor de filmes."""
    if entry.version == 1:
        d = entry.data
        uid = f"{d[CONF_CITY_ID]}_{d.get(CONF_PARTNERSHIP, DEFAULT_PARTNERSHIP)}_{d[CONF_THEATER]}"

        @callback
        def _migrate(reg: er.RegistryEntry) -> dict | None:
            if reg.unique_id == f"ingresso_{uid}":
                return {"new_unique_id": f"{uid}_filmes_em_cartaz"}
            return None

        await er.async_migrate_entries(hass, entry.entry_id, _migrate)
        hass.config_entries.async_update_entry(entry, unique_id=uid, version=2)
        LOGGER.debug("Entrada %s migrada para v2 (%s)", entry.title, uid)
    return True
