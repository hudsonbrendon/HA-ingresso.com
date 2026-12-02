"""Sensores binários: sessão em andamento, sessão hoje, pré-venda."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import IngressoConfigEntry, IngressoCoordinator, IngressoData
from .entity import IngressoEntity


def _remaining_today(d: IngressoData, now: datetime) -> list[dict[str, Any]]:
    return [s for s in d.on_day(now.date().isoformat()) if s["start"] > now]


def _presale(d: IngressoData, now: datetime) -> list[str]:
    ids = {s["movie_id"] for s in d.upcoming(now)}
    return sorted(
        m["title"] for m in d.movies.values() if m["presale"] and m["id"] in ids
    )


@dataclass(frozen=True, kw_only=True)
class IngressoBinaryDescription(BinarySensorEntityDescription):
    """Descrição com funções de estado e atributos."""

    is_on_fn: Callable[[IngressoData, datetime], bool]
    attrs_fn: Callable[[IngressoData, datetime], dict[str, Any]] = lambda d, now: {}


BINARY_SENSORS: tuple[IngressoBinaryDescription, ...] = (
    IngressoBinaryDescription(
        key="sessao_em_andamento",
        icon="mdi:projector",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda d, now: bool(d.running(now)),
        attrs_fn=lambda d, now: {
            "filmes": [
                {
                    "filme": s["title"],
                    "sala": s["room"],
                    "termina": s["end"].isoformat(),
                }
                for s in d.running(now)
            ]
        },
    ),
    IngressoBinaryDescription(
        key="tem_sessao_hoje",
        icon="mdi:calendar-today",
        is_on_fn=lambda d, now: bool(_remaining_today(d, now)),
        attrs_fn=lambda d, now: {"restantes": len(_remaining_today(d, now))},
    ),
    IngressoBinaryDescription(
        key="pre_venda",
        icon="mdi:ticket-percent",
        is_on_fn=lambda d, now: bool(_presale(d, now)),
        attrs_fn=lambda d, now: {"filmes": _presale(d, now)},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IngressoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Cria os sensores binários do cinema."""
    async_add_entities(
        IngressoBinarySensor(entry.runtime_data, d) for d in BINARY_SENSORS
    )


class IngressoBinarySensor(IngressoEntity, BinarySensorEntity):
    """Sensor binário calculado do snapshot + relógio."""

    entity_description: IngressoBinaryDescription

    def __init__(
        self, coordinator: IngressoCoordinator, desc: IngressoBinaryDescription
    ) -> None:
        """Inicializa."""
        super().__init__(coordinator, desc.key)
        self.entity_description = desc

    @property
    def is_on(self) -> bool:
        """Estado."""
        return self.entity_description.is_on_fn(self.coordinator.data, dt_util.now())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Atributos."""
        return self.entity_description.attrs_fn(self.coordinator.data, dt_util.now())
