"""Sensores do cinema (programação, sessões, preços) e da cidade (estreias)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import COMING_SOON_DAYS, FULL_THRESHOLD
from .coordinator import IngressoConfigEntry, IngressoCoordinator, IngressoData
from .entity import IngressoEntity
from .logic import day_label, session_out, theater_summary, upcoming_media

LIST_ATTRS = frozenset(
    {"data", "filmes", "sessoes", "datas", "salas", "telefones", "formatos"}
)


def _brief(s: dict[str, Any] | None) -> dict[str, Any]:
    if not s:
        return {}
    return {
        "filme": s["title"],
        "inicio": s["start"].isoformat(),
        "sala": s["room"],
        "formatos": s["formats"],
        "preco": s["price"],
        "meia": s.get("half_price"),
        "link": s["url"],
    }


def _next_known(d: IngressoData, now: datetime) -> dict[str, Any] | None:
    """Próxima sessão com lotação conhecida (as de hoje)."""
    return next((s for s in d.upcoming(now) if s.get("occupancy")), None)


def _occupancy_attrs(d: IngressoData, now: datetime) -> dict[str, Any]:
    s = _next_known(d, now)
    if not s:
        return {}
    o = s["occupancy"]
    return {
        **_brief(s),
        "livres": o["free"],
        "ocupados": o["occupied"],
        "total": o["total"],
        "acessiveis_livres": o["accessible_free"],
    }


def _filling(d: IngressoData, now: datetime) -> list[dict[str, Any]]:
    return [
        s
        for s in _today(d, now)
        if s["start"] > now
        and (s.get("occupancy") or {}).get("pct", 0) >= FULL_THRESHOLD
    ]


def _cheapest_half(d: IngressoData, now: datetime) -> dict[str, Any] | None:
    halves = [s for s in _today(d, now) if s["start"] > now and s.get("half_price")]
    return min(halves, key=lambda s: s["half_price"]) if halves else None


def _today(d: IngressoData, now: datetime) -> list[dict[str, Any]]:
    return d.on_day(now.date().isoformat())


def _movies_upcoming(d: IngressoData, now: datetime) -> list[dict[str, Any]]:
    ids = {s["movie_id"] for s in d.upcoming(now)}
    return sorted(
        (m for m in d.movies.values() if m["id"] in ids), key=lambda m: m["title"] or ""
    )


def _theater_attrs(d: IngressoData, now: datetime) -> dict[str, Any]:
    movies = _movies_upcoming(d, now)
    return {
        **theater_summary(d.theater),
        "filmes": [m["title"] for m in movies],
        "datas": [
            {
                "date": x["date"],
                "label": day_label(date.fromisoformat(x["date"]), now.date()),
                "types": x["types"],
            }
            for x in d.dates
            if x["date"] >= now.date().isoformat()
        ],
        "data": upcoming_media(
            movies, theater=d.theater.get("name"), city=d.theater.get("cityName")
        ),
    }


def _price(
    pick: Callable[..., dict[str, Any]],
) -> Callable[[IngressoData, datetime], dict | None]:
    def inner(d: IngressoData, now: datetime) -> dict[str, Any] | None:
        priced = [s for s in d.upcoming(now) if s["price"]]
        return pick(priced, key=lambda s: s["price"]) if priced else None

    return inner


_cheapest = _price(min)
_priciest = _price(max)


def _next(d: IngressoData, now: datetime) -> dict[str, Any] | None:
    return next(iter(d.upcoming(now)), None)


def _premieres_until(d: IngressoData, now: datetime, days: int) -> list[dict[str, Any]]:
    limit = (now.date() + timedelta(days=days)).isoformat()
    return [
        m for m in d.coming_soon if now.date().isoformat() <= m["premiere"] <= limit
    ]


def _next_premieres(d: IngressoData, now: datetime) -> list[dict[str, Any]]:
    """Filmes que estreiam no próximo dia de estreia."""
    soon = _premieres_until(d, now, COMING_SOON_DAYS)
    return [m for m in soon if m["premiere"] == soon[0]["premiere"]] if soon else []


def _movie_list(movies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "titulo": m["title"],
            "estreia": m["premiere"],
            "pre_venda": m["presale"],
            "link": m["url"],
        }
        for m in movies
    ]


@dataclass(frozen=True, kw_only=True)
class IngressoSensorDescription(SensorEntityDescription):
    """Descrição de sensor com função de valor e de atributos."""

    value_fn: Callable[[IngressoData, datetime], Any]
    attrs_fn: Callable[[IngressoData, datetime], dict[str, Any]] = lambda d, now: {}
    picture_fn: Callable[[IngressoData, datetime], str | None] | None = None
    city: bool = False


THEATER_SENSORS: tuple[IngressoSensorDescription, ...] = (
    IngressoSensorDescription(
        key="filmes_em_cartaz",
        icon="mdi:movie-open",
        native_unit_of_measurement="filmes",
        value_fn=lambda d, now: len(_movies_upcoming(d, now)),
        attrs_fn=_theater_attrs,
    ),
    IngressoSensorDescription(
        key="sessoes_hoje",
        icon="mdi:filmstrip",
        native_unit_of_measurement="sessões",
        value_fn=lambda d, now: len(_today(d, now)),
        attrs_fn=lambda d, now: {
            "sessoes": [
                {**session_out(s), "passou": s["start"] <= now} for s in _today(d, now)
            ]
        },
    ),
    IngressoSensorDescription(
        key="sessoes_restantes_hoje",
        icon="mdi:clock-start",
        native_unit_of_measurement="sessões",
        value_fn=lambda d, now: sum(s["start"] > now for s in _today(d, now)),
    ),
    IngressoSensorDescription(
        key="proxima_sessao",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d, now: (s := _next(d, now)) and s["start"],
        attrs_fn=lambda d, now: _brief(_next(d, now)),
        picture_fn=lambda d, now: (
            (s := _next(d, now)) and d.movies[s["movie_id"]]["poster"]
        ),
    ),
    IngressoSensorDescription(
        key="menor_preco",
        icon="mdi:cash-minus",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="BRL",
        suggested_display_precision=2,
        value_fn=lambda d, now: (s := _cheapest(d, now)) and s["price"],
        attrs_fn=lambda d, now: _brief(_cheapest(d, now)),
    ),
    IngressoSensorDescription(
        key="maior_preco",
        icon="mdi:cash-plus",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="BRL",
        suggested_display_precision=2,
        value_fn=lambda d, now: (s := _priciest(d, now)) and s["price"],
        attrs_fn=lambda d, now: _brief(_priciest(d, now)),
    ),
    IngressoSensorDescription(
        key="ocupacao_proxima_sessao",
        icon="mdi:seat-passenger",
        native_unit_of_measurement="%",
        value_fn=lambda d, now: (s := _next_known(d, now)) and s["occupancy"]["pct"],
        attrs_fn=_occupancy_attrs,
    ),
    IngressoSensorDescription(
        key="assentos_livres_proxima_sessao",
        icon="mdi:seat",
        native_unit_of_measurement="assentos",
        value_fn=lambda d, now: (s := _next_known(d, now)) and s["occupancy"]["free"],
        attrs_fn=_occupancy_attrs,
    ),
    IngressoSensorDescription(
        key="sessoes_lotando_hoje",
        icon="mdi:account-group",
        native_unit_of_measurement="sessões",
        value_fn=lambda d, now: len(_filling(d, now)),
        attrs_fn=lambda d, now: {
            "sessoes": [
                {**_brief(s), "ocupacao": s["occupancy"]["pct"]}
                for s in _filling(d, now)
            ]
        },
    ),
    IngressoSensorDescription(
        key="menor_meia_entrada",
        icon="mdi:ticket-percent-outline",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="BRL",
        suggested_display_precision=2,
        value_fn=lambda d, now: (s := _cheapest_half(d, now)) and s["half_price"],
        attrs_fn=lambda d, now: _brief(_cheapest_half(d, now)),
    ),
    IngressoSensorDescription(
        key="filmes_em_pre_venda",
        icon="mdi:ticket-percent",
        native_unit_of_measurement="filmes",
        value_fn=lambda d, now: sum(m["presale"] for m in _movies_upcoming(d, now)),
        attrs_fn=lambda d, now: {
            "filmes": _movie_list([m for m in _movies_upcoming(d, now) if m["presale"]])
        },
    ),
    IngressoSensorDescription(
        key="dias_com_programacao",
        icon="mdi:calendar-range",
        native_unit_of_measurement="dias",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d, now: sum(
            x["date"] >= now.date().isoformat() for x in d.dates
        ),
        attrs_fn=lambda d, now: {
            "ultimo_dia": d.dates[-1]["date"] if d.dates else None,
            "formatos": sorted({t for x in d.dates for t in x["types"]}),
        },
    ),
    IngressoSensorDescription(
        key="salas",
        icon="mdi:seat",
        native_unit_of_measurement="salas",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d, now: d.theater.get("totalRooms"),
        attrs_fn=lambda d, now: {
            "salas": [r.get("name") for r in d.theater.get("rooms") or []]
        },
    ),
)

CITY_SENSORS: tuple[IngressoSensorDescription, ...] = (
    IngressoSensorDescription(
        key="em_cartaz_na_cidade",
        icon="mdi:movie-open-star",
        native_unit_of_measurement="filmes",
        city=True,
        value_fn=lambda d, now: len(d.now_playing_city),
        attrs_fn=lambda d, now: {
            "filmes": _movie_list(d.now_playing_city),
            "data": upcoming_media(d.now_playing_city),
        },
    ),
    IngressoSensorDescription(
        key="em_breve",
        icon="mdi:movie-roll",
        native_unit_of_measurement="filmes",
        city=True,
        value_fn=lambda d, now: len(_premieres_until(d, now, COMING_SOON_DAYS)),
        attrs_fn=lambda d, now: {
            "filmes": _movie_list(_premieres_until(d, now, COMING_SOON_DAYS)),
            "data": upcoming_media(_premieres_until(d, now, COMING_SOON_DAYS)),
        },
    ),
    IngressoSensorDescription(
        key="estreias_da_semana",
        icon="mdi:calendar-star",
        native_unit_of_measurement="filmes",
        city=True,
        value_fn=lambda d, now: len(_premieres_until(d, now, 7)),
        attrs_fn=lambda d, now: {"filmes": _movie_list(_premieres_until(d, now, 7))},
    ),
    IngressoSensorDescription(
        key="proxima_estreia",
        device_class=SensorDeviceClass.DATE,
        city=True,
        value_fn=lambda d, now: (
            (m := _next_premieres(d, now))
            and date.fromisoformat(m[0]["premiere"])
            or None
        ),
        attrs_fn=lambda d, now: {"filmes": _movie_list(_next_premieres(d, now))},
        picture_fn=lambda d, now: (
            (m := _next_premieres(d, now)) and m[0]["poster"] or None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IngressoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Cria os sensores do cinema (e da cidade, se esta entrada for a dona)."""
    coordinator = entry.runtime_data
    descriptions = THEATER_SENSORS + (CITY_SENSORS if coordinator.city_owner else ())
    async_add_entities(IngressoSensor(coordinator, desc) for desc in descriptions)


class IngressoSensor(IngressoEntity, SensorEntity):
    """Sensor calculado a partir do snapshot do coordenador e do relógio."""

    entity_description: IngressoSensorDescription
    # Listas grandes (pôsteres, sinopses, sessões) não vão pro banco do recorder.
    _unrecorded_attributes = LIST_ATTRS

    def __init__(
        self, coordinator: IngressoCoordinator, desc: IngressoSensorDescription
    ) -> None:
        """Inicializa o sensor."""
        super().__init__(coordinator, desc.key, city=desc.city)
        self.entity_description = desc

    @property
    def native_value(self) -> Any:
        """Valor atual."""
        return self.entity_description.value_fn(self.coordinator.data, dt_util.now())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Atributos."""
        return self.entity_description.attrs_fn(self.coordinator.data, dt_util.now())

    @property
    def entity_picture(self) -> str | None:
        """Pôster do filme, quando o sensor é sobre um filme."""
        if fn := self.entity_description.picture_fn:
            return fn(self.coordinator.data, dt_util.now())
        return None
