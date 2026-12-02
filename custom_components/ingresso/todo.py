"""Lista de interesse como lista de tarefas do HA (dá pra editar pelo app, card ou voz)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import IngressoConfigEntry
from .entity import IngressoEntity
from .logic import split_format
from .watchlist import Watchlist


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IngressoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Uma lista só, no dispositivo da cidade."""
    if entry.runtime_data.city_owner:
        async_add_entities(
            [WatchlistEntity(entry.runtime_data, "lista_de_interesse", city=True)]
        )


def _formats(wl: Watchlist) -> set[str]:
    """Formatos que aparecem na programação (DUB, LEG, 3D, D-BOX, VIP...)."""
    return {f for c in wl.coordinators() for s in c.data.sessions for f in s["formats"]}


class WatchlistEntity(IngressoEntity, TodoListEntity):
    """Filmes que você quer ver. Estado = quantos ainda não foram vistos."""

    _attr_icon = "mdi:movie-star"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    @property
    def _wl(self) -> Watchlist:
        return self.hass.data[DOMAIN]

    async def async_added_to_hass(self) -> None:
        """Atualiza quando a lista muda."""
        await super().async_added_to_hass()
        self.async_on_remove(self._wl.async_add_listener(self.async_write_ha_state))

    @property
    def todo_items(self) -> list[TodoItem]:
        """Itens com o status de onde/quando está passando na descrição."""
        return [
            TodoItem(
                uid=i["uid"],
                summary=i["summary"] + (f" ({i['format']})" if i.get("format") else ""),
                status=TodoItemStatus(i["status"]),
                description=self._wl.describe(i),
            )
            for i in self._wl.items
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """IDs acompanhados (o card usa pra marcar os pôsteres)."""
        return {
            "ingresso_watchlist": True,
            "movie_ids": [
                i["movie_id"]
                for i in self._wl.items
                if i.get("movie_id") and i["status"] == "needs_action"
            ],
        }

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """'Duna (D-BOX)' acompanha só sessões D-BOX."""
        title, fmt = split_format(item.summary or "", _formats(self._wl))
        self._wl.add(title, fmt=fmt)

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Marcar como visto / renomear."""
        title, fmt = split_format(item.summary or "", _formats(self._wl))
        self._wl.update(
            item.uid,
            summary=title,
            format=fmt,
            status=item.status.value if item.status else None,
        )

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Remove."""
        self._wl.remove(uids)
