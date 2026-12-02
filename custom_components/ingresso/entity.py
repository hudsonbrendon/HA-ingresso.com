"""Entidades base: dispositivo do cinema e dispositivo da cidade."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    CONF_CITY_ID,
    CONF_CITY_NAME,
    CONF_PARTNERSHIP,
    DOMAIN,
    SITE_URL,
)
from .coordinator import IngressoCoordinator


class IngressoEntity(CoordinatorEntity[IngressoCoordinator]):
    """Entidade de um cinema (ou, com city=True, da cidade dele)."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self, coordinator: IngressoCoordinator, key: str, city: bool = False
    ) -> None:
        """Inicializa a entidade."""
        super().__init__(coordinator)
        self._attr_translation_key = key
        entry = coordinator.config_entry
        if city:
            city_uid = f"city_{entry.data[CONF_CITY_ID]}_{entry.data[CONF_PARTNERSHIP]}"
            self._attr_unique_id = f"{city_uid}_{key}"
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, city_uid)},
                name=f"Ingresso.com {entry.data[CONF_CITY_NAME]}",
                manufacturer="Ingresso.com",
                model="Cidade",
                entry_type=DeviceEntryType.SERVICE,
                configuration_url=SITE_URL,
            )
            return
        theater = coordinator.data.theater
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=theater.get("name"),
            manufacturer=theater.get("corporation") or "Ingresso.com",
            model=f"Cinema · {theater.get('totalRooms') or '?'} salas",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=(theater.get("siteURL") or SITE_URL).split("&ing_")[0],
        )
