"""Coordenador: uma consulta por cinema a cada N minutos, compartilhada por todas as entidades."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import IngressoApiClient, IngressoApiError, IngressoNotFoundError
from .const import (
    COMING_SOON_DAYS,
    EVENT_SCHEDULE,
    CONF_CITY_ID,
    CONF_SCAN_INTERVAL,
    CONF_THEATER,
    CONF_THEATER_NAME,
    CONF_THEATER_URL_KEY,
    DEFAULT_SCAN_INTERVAL,
    LOGGER,
)
from .logic import (
    build_schedule,
    coming_soon,
    enrich,
    half_price,
    match_theater,
    movie_info,
    seat_summary,
    ticket_summary,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

type IngressoConfigEntry = ConfigEntry[IngressoCoordinator]


@dataclass
class IngressoData:
    """Snapshot do cinema (e da cidade, se esta entrada for a dona dela)."""

    theater: dict[str, Any]
    movies: dict[str, dict[str, Any]]
    sessions: list[dict[str, Any]]
    dates: list[dict[str, Any]]
    now_playing_city: list[dict[str, Any]] = field(default_factory=list)
    coming_soon: list[dict[str, Any]] = field(default_factory=list)

    def upcoming(self, now: datetime) -> list[dict[str, Any]]:
        """Sessões que ainda não começaram."""
        return [s for s in self.sessions if s["start"] > now]

    def on_day(self, day: str) -> list[dict[str, Any]]:
        """Sessões de um dia (AAAA-MM-DD, no fuso do cinema)."""
        return [s for s in self.sessions if s["start"].date().isoformat() == day]

    def running(self, now: datetime) -> list[dict[str, Any]]:
        """Sessões em andamento agora."""
        return [s for s in self.sessions if s["start"] <= now < s["end"]]


class IngressoCoordinator(DataUpdateCoordinator[IngressoData]):
    """Busca detalhes, programação e (na entrada dona da cidade) estreias."""

    config_entry: IngressoConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: IngressoConfigEntry,
        client: IngressoApiClient,
        city_owner: bool,
    ) -> None:
        """Inicializa o coordenador."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"ingresso {entry.title}",
            update_interval=timedelta(
                minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self.city_owner = city_owner
        # Detalhes de filme mudam pouco: guardados entre atualizações (id → evento bruto).
        self._details: dict[str, dict[str, Any]] = {}
        # Tipos de ingresso por sessão não mudam: cache (id → lista).
        self._tickets: dict[str, list[dict[str, Any]]] = {}
        self._movie_ids: set[str] | None = None
        self._titles: dict[str, str] = {}
        self._booking_limit = asyncio.Semaphore(4)

    async def _async_update_data(self) -> IngressoData:
        data = self.config_entry.data
        try:
            try:
                theater = await self.client.theater(data[CONF_THEATER])
            except IngressoNotFoundError:
                theater = await self._relocate_theater()
            days, playing = await asyncio.gather(
                self.client.sessions(data[CONF_CITY_ID], theater["id"]),
                self.client.now_playing_city(data[CONF_CITY_ID]),
            )
            soon = (
                await self.client.coming_soon(data[CONF_CITY_ID])
                if self.city_owner
                else []
            )
        except IngressoApiError as err:
            raise UpdateFailed(f"Erro ao consultar a Ingresso.com: {err}") from err
        schedule = build_schedule(days)
        self._details.update({str(m["id"]): m for m in [*playing, *soon]})
        await self._fetch_missing_details(schedule["movies"])
        enrich(schedule["movies"], self._details)
        await self._fetch_booking_today(schedule["sessions"])
        self._detect_schedule_change(theater, schedule)

        if (
            theater.get("urlKey")
            and data.get(CONF_THEATER_URL_KEY) != theater["urlKey"]
        ):
            self._update_entry(theater)

        return IngressoData(
            theater=theater,
            movies=schedule["movies"],
            sessions=schedule["sessions"],
            dates=schedule["dates"],
            now_playing_city=[movie_info(m) for m in playing]
            if self.city_owner
            else [],
            coming_soon=coming_soon(soon, dt_util.now().date(), COMING_SOON_DAYS),
        )

    async def booking(self, session: dict[str, Any], with_map: bool) -> dict[str, Any]:
        """Ocupação (e mapa) + tipos de ingresso de uma sessão, ao vivo."""
        sid, sector = session["id"], session.get("sector")
        if not sector:
            return {"occupancy": None, "tickets": []}
        async with self._booking_limit:
            seats = await self.client.seats(sid, sector)
            if sid not in self._tickets:
                self._tickets[sid] = ticket_summary(
                    await self.client.tickets(sid, sector)
                )
        return {
            "occupancy": seat_summary(seats, with_map),
            "tickets": self._tickets[sid],
        }

    async def _fetch_booking_today(self, sessions: list[dict[str, Any]]) -> None:
        """Lotação e meia-entrada das sessões que ainda vão começar hoje.

        ponytail: só hoje (≈15 sessões/cinema por atualização); outros dias vêm sob
        demanda pela ação get_session.
        """
        now = dt_util.now()
        today = [
            s for s in sessions if s["start"] > now and s["start"].date() == now.date()
        ]
        results = await asyncio.gather(
            *(self.booking(s, with_map=False) for s in today), return_exceptions=True
        )
        for s, res in zip(today, results, strict=True):
            if isinstance(res, dict):
                s["occupancy"] = res["occupancy"]
                s["half_price"] = half_price(res["tickets"])
                s["tickets"] = res["tickets"]
        self._tickets = {
            k: v for k, v in self._tickets.items() if k in {s["id"] for s in sessions}
        }

    def _detect_schedule_change(
        self, theater: dict[str, Any], schedule: dict[str, Any]
    ) -> None:
        """Evento quando um filme entra ou sai da programação do cinema."""
        now = dt_util.now()
        ids = {s["movie_id"] for s in schedule["sessions"] if s["start"] > now}
        self._titles.update({mid: m["title"] for mid, m in schedule["movies"].items()})
        if self._movie_ids is not None and ids != self._movie_ids:
            added = sorted(filter(None, map(self._titles.get, ids - self._movie_ids)))
            removed = sorted(filter(None, map(self._titles.get, self._movie_ids - ids)))
            if added or removed:
                self.hass.bus.async_fire(
                    EVENT_SCHEDULE,
                    {
                        "cinema": theater.get("name"),
                        "entraram": added,
                        "sairam": removed,
                    },
                )
        self._movie_ids = ids

    async def _fetch_missing_details(self, movies: dict[str, dict[str, Any]]) -> None:
        """Filme que não está nas listas da cidade (pré-venda distante, evento): busca 1x."""
        missing = [mid for mid in movies if mid not in self._details]
        results = await asyncio.gather(
            *(self.client.event(mid) for mid in missing), return_exceptions=True
        )
        for mid, raw in zip(missing, results, strict=True):
            # Falhou? Guarda vazio pra não insistir a cada atualização.
            self._details[mid] = raw if isinstance(raw, dict) else {}

    async def _relocate_theater(self) -> dict[str, Any]:
        """O cinema sumiu pelo ID (a Ingresso às vezes recadastra): procura pelo nome."""
        data = self.config_entry.data
        found = match_theater(
            await self.client.theaters(data[CONF_CITY_ID]),
            data.get(CONF_THEATER_NAME),
            data.get(CONF_THEATER_URL_KEY),
        )
        if found is None:
            raise UpdateFailed(
                f"O cinema {data.get(CONF_THEATER_NAME)} não existe mais na Ingresso.com"
            )
        LOGGER.warning(
            "%s mudou de ID na Ingresso.com (%s → %s); entrada atualizada",
            data.get(CONF_THEATER_NAME),
            data[CONF_THEATER],
            found["id"],
        )
        theater = await self.client.theater(found["id"])
        self._update_entry(theater)
        return theater

    def _update_entry(self, theater: dict[str, Any]) -> None:
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={
                **self.config_entry.data,
                CONF_THEATER: str(theater["id"]),
                CONF_THEATER_NAME: theater.get("name"),
                CONF_THEATER_URL_KEY: theater.get("urlKey"),
            },
        )
