"""Config flow: cidade → cinema. Opções: intervalo de atualização."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import IngressoApiClient, IngressoApiError
from .const import (
    CONF_CITY_ID,
    CONF_CITY_NAME,
    CONF_PARTNERSHIP,
    CONF_SCAN_INTERVAL,
    CONF_THEATER,
    CONF_THEATER_NAME,
    CONF_THEATER_URL_KEY,
    DEFAULT_PARTNERSHIP,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


def _dropdown(options: list[SelectOptionDict]) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options, mode=SelectSelectorMode.DROPDOWN, sort=False
        )
    )


class IngressoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Escolhe a cidade e depois o cinema."""

    VERSION = 2

    def __init__(self) -> None:
        """Inicializa."""
        self._cities: list[dict[str, Any]] = []
        self._theaters: list[dict[str, Any]] = []
        self._city: dict[str, Any] = {}

    @property
    def _client(self) -> IngressoApiClient:
        return IngressoApiClient(
            async_get_clientsession(self.hass), DEFAULT_PARTNERSHIP
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Cidade."""
        if not self._cities:
            try:
                self._cities = await self._client.cities()
            except IngressoApiError:
                return self.async_abort(reason="cannot_connect")
        if user_input is not None:
            self._city = next(
                c for c in self._cities if c["id"] == user_input[CONF_CITY_ID]
            )
            return await self.async_step_theater()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CITY_ID): _dropdown(
                        [
                            SelectOptionDict(
                                value=c["id"], label=f"{c['name']} - {c['uf']}"
                            )
                            for c in self._cities
                        ]
                    )
                }
            ),
        )

    async def async_step_theater(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Cinema da cidade escolhida."""
        if user_input is None:
            try:
                self._theaters = await self._client.theaters(self._city["id"])
            except IngressoApiError:
                return self.async_abort(reason="cannot_connect")
            if not self._theaters:
                return self.async_abort(
                    reason="no_theaters",
                    description_placeholders={"city_name": self._city["name"]},
                )
        else:
            theater = next(
                t for t in self._theaters if t["id"] == user_input[CONF_THEATER]
            )
            await self.async_set_unique_id(
                f"{self._city['id']}_{DEFAULT_PARTNERSHIP}_{theater['id']}"
            )
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=theater["name"],
                data={
                    CONF_CITY_ID: self._city["id"],
                    CONF_CITY_NAME: self._city["name"],
                    CONF_PARTNERSHIP: DEFAULT_PARTNERSHIP,
                    CONF_THEATER: theater["id"],
                    CONF_THEATER_NAME: theater["name"],
                    CONF_THEATER_URL_KEY: theater.get("urlKey"),
                },
            )
        return self.async_show_form(
            step_id="theater",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_THEATER): _dropdown(
                        [
                            SelectOptionDict(
                                value=t["id"],
                                label=f"{t['name']} ({t.get('neighborhood') or t.get('address') or ''})",
                            )
                            for t in sorted(self._theaters, key=lambda t: t["name"])
                        ]
                    )
                }
            ),
            description_placeholders={"city_name": self._city["name"]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> IngressoOptionsFlow:
        """Opções."""
        return IngressoOptionsFlow()


class IngressoOptionsFlow(OptionsFlow):
    """Intervalo de atualização (minutos)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Única etapa."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=10,
                            max=720,
                            step=5,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="min",
                        )
                    )
                }
            ),
        )
