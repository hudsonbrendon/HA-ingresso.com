"""Calendários: sessões do cinema e estreias da cidade."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import IngressoConfigEntry
from .entity import IngressoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IngressoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Cria os calendários."""
    coordinator = entry.runtime_data
    entities: list[CalendarEntity] = [SessionsCalendar(coordinator, "programacao")]
    if coordinator.city_owner:
        entities.append(PremieresCalendar(coordinator, "estreias", city=True))
    async_add_entities(entities)


def _money(value: float | None) -> str:
    return f"R$ {value:.2f}".replace(".", ",") if value else "preço não informado"


class SessionsCalendar(IngressoEntity, CalendarEntity):
    """Uma entrada por sessão: filme, sala, formato, preço e link de compra."""

    _attr_icon = "mdi:calendar-clock"

    def _event(self, s: dict[str, Any]) -> CalendarEvent:
        t = self.coordinator.data.theater
        formats = " · ".join(s["formats"])
        return CalendarEvent(
            start=s["start"],
            end=s["end"],
            summary=f"{s['title']} ({formats})" if formats else s["title"],
            description="\n".join(
                p for p in (f"{s['room']} · {_money(s['price'])}", s["url"]) if p
            ),
            location=f"{t.get('name')} - {t.get('address')}, {t.get('number')}",
            uid=s["id"],
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Sessão em andamento ou a próxima."""
        now = dt_util.now()
        s = next((s for s in self.coordinator.data.sessions if s["end"] > now), None)
        return self._event(s) if s else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Sessões no intervalo."""
        return [
            self._event(s)
            for s in self.coordinator.data.sessions
            if s["end"] > start_date and s["start"] < end_date
        ]


class PremieresCalendar(IngressoEntity, CalendarEntity):
    """Estreias como eventos de dia inteiro."""

    _attr_icon = "mdi:calendar-star"

    def _events(self) -> list[CalendarEvent]:
        return [
            CalendarEvent(
                start=(day := date.fromisoformat(m["premiere"])),
                end=day + timedelta(days=1),
                summary=f"Estreia: {m['title']}",
                description="\n".join(
                    p for p in (", ".join(m["genres"]), m["synopsis"], m["url"]) if p
                ),
                uid=f"estreia_{m['id']}",
            )
            for m in self.coordinator.data.coming_soon
        ]

    @property
    def event(self) -> CalendarEvent | None:
        """Próxima estreia."""
        today = dt_util.now().date()
        return next((e for e in self._events() if e.start >= today), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Estreias no intervalo."""
        return [
            e
            for e in self._events()
            if e.end > start_date.date() and e.start < end_date.date()
        ]
