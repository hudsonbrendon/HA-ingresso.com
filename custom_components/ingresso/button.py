"""Botão para atualizar a programação na hora."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import IngressoConfigEntry
from .entity import IngressoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IngressoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Cria o botão."""
    async_add_entities([IngressoRefreshButton(entry.runtime_data, "atualizar")])


class IngressoRefreshButton(IngressoEntity, ButtonEntity):
    """Força uma nova consulta à Ingresso.com."""

    _attr_icon = "mdi:refresh"

    async def async_press(self) -> None:
        """Atualiza."""
        await self.coordinator.async_request_refresh()
