"""Cliente da API pública de conteúdo da Ingresso.com (api-content.ingresso.com/v0)."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import API_URL, BOOKING_URL

TIMEOUT = aiohttp.ClientTimeout(total=30)


class IngressoApiError(Exception):
    """Falha ao falar com a API."""


class IngressoNotFoundError(IngressoApiError):
    """Recurso não existe mais (ex.: cinema mudou de ID)."""


class IngressoApiClient:
    """Endpoints usados pela integração. Todos públicos, sem autenticação."""

    def __init__(self, session: aiohttp.ClientSession, partnership: str) -> None:
        """Inicializa o cliente."""
        self._session = session
        self._partnership = partnership

    async def _get(
        self, path: str, params: dict[str, Any] | None = None, base: str = API_URL
    ) -> Any:
        try:
            async with self._session.get(
                f"{base}{path}",
                params=params,
                timeout=TIMEOUT,
                headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
            ) as resp:
                if resp.status == 404:
                    raise IngressoNotFoundError(path)
                if resp.status == 204:
                    return None
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except (TimeoutError, asyncio.TimeoutError, aiohttp.ClientError) as err:
            raise IngressoApiError(f"{path}: {err}") from err

    async def states(self) -> list[dict[str, Any]]:
        """Estados com suas cidades."""
        return await self._get("/states") or []

    async def cities(self) -> list[dict[str, Any]]:
        """Todas as cidades atendidas, em ordem alfabética."""
        cities = [c for s in await self.states() for c in s.get("cities") or []]
        return sorted(cities, key=lambda c: (c["name"], c["uf"]))

    async def theaters(self, city_id: str) -> list[dict[str, Any]]:
        """Cinemas de uma cidade."""
        data = await self._get(
            f"/theaters/city/{city_id}/partnership/{self._partnership}"
        )
        return (data or {}).get("items") or []

    async def theater(self, theater_id: str) -> dict[str, Any]:
        """Detalhes do cinema (endereço, telefone, salas, geolocalização)."""
        return await self._get(
            f"/theaters/{theater_id}/partnership/{self._partnership}"
        )

    async def event(self, event_id: str) -> dict[str, Any]:
        """Detalhes do filme (sinopse, elenco, direção, estreia)."""
        return await self._get(f"/events/{event_id}/partnership/{self._partnership}")

    async def sessions(self, city_id: str, theater_id: str) -> list[dict[str, Any]]:
        """Programação completa do cinema (~30 dias), agrupada por dia → filme → sala."""
        return (
            await self._get(
                f"/sessions/city/{city_id}/theater/{theater_id}/partnership/{self._partnership}"
            )
            or []
        )

    async def now_playing_city(self, city_id: str) -> list[dict[str, Any]]:
        """Filmes em cartaz na cidade (todos os cinemas)."""
        data = await self._get(
            f"/events/city/{city_id}/partnership/{self._partnership}"
        )
        return (data or {}).get("items") or []

    async def coming_soon(self, city_id: str) -> list[dict[str, Any]]:
        """Próximas estreias (a API ignora a cidade e devolve a lista nacional)."""
        data = await self._get(
            f"/events/coming-soon/partnership/{self._partnership}", {"cityId": city_id}
        )
        return (data or {}).get("items") or []

    async def seats(self, session_id: str, sector: str) -> dict[str, Any]:
        """Mapa de assentos da sessão (status de cada cadeira)."""
        return await self._get(
            f"/sessions/{session_id}/sections/{sector}/seats", base=BOOKING_URL
        )

    async def tickets(self, session_id: str, sector: str) -> dict[str, Any]:
        """Tipos de ingresso (inteira, meia, meias de parceiros) com taxa."""
        return await self._get(
            f"/sessions/{session_id}/sections/{sector}/tickets", base=BOOKING_URL
        )
