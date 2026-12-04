"""Lista de interesse: filmes que você quer ver, com aviso de pré-venda, estreia e formato."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_WATCHLIST
from .logic import match_movie

if TYPE_CHECKING:
    from .coordinator import IngressoCoordinator

STORAGE_VERSION = 1


def _br(day: str) -> str:
    return f"{day[8:10]}/{day[5:7]}"


class Watchlist:
    """Itens persistidos + chaves de aviso já enviados (não repete após restart)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Inicializa."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.watchlist"
        )
        self.items: list[dict[str, Any]] = []
        self._notified: set[str] = set()
        self._listeners: list[Callable[[], None]] = []
        self._silent = False

    async def async_load(self) -> None:
        """Lê do disco."""
        data = await self._store.async_load() or {}
        self.items = data.get("items", [])
        self._notified = set(data.get("notified", []))

    def _save(self) -> None:
        self._store.async_delay_save(
            lambda: {"items": self.items, "notified": sorted(self._notified)}, 1
        )
        for listener in self._listeners:
            listener()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Avisa a entidade de lista quando algo muda."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    # --- edição -------------------------------------------------------------------------

    def find(self, key: str) -> dict[str, Any] | None:
        """Item pelo uid, ID do filme ou título."""
        return next(
            (
                i
                for i in self.items
                if key in (i["uid"], i.get("movie_id"))
                or i["summary"].casefold() == key.casefold()
            ),
            None,
        )

    def add(
        self, summary: str, movie_id: str | None = None, fmt: str | None = None
    ) -> dict[str, Any]:
        """Adiciona (ou atualiza o formato de um item que já existe)."""
        if existing := self.find(movie_id or summary):
            existing["format"] = fmt or existing.get("format")
            existing["status"] = "needs_action"
            self._save()
            return existing
        item = {
            "uid": uuid.uuid4().hex,
            "summary": summary,
            "movie_id": movie_id,
            "format": fmt,
            "status": "needs_action",
            "added": dt_util.now().isoformat(),
        }
        self.items.append(item)
        # O que já é verdade agora aparece na descrição; aviso só do que mudar depois.
        self.async_check(silent=item["uid"])
        self._save()
        return item

    def update(self, uid: str, **changes: Any) -> None:
        """Atualiza campos de um item."""
        if item := self.find(uid):
            if "summary" in changes and changes["summary"] != item["summary"]:
                item["movie_id"] = None  # título novo → casar de novo
            item.update({k: v for k, v in changes.items() if v is not None})
            self.async_check()
            self._save()

    def remove(self, uids: list[str]) -> None:
        """Remove itens (e esquece os avisos deles)."""
        gone = [i for i in self.items if i["uid"] in uids or i.get("movie_id") in uids]
        for item in gone:
            self.items.remove(item)
            if mid := item.get("movie_id"):
                self._notified = {
                    k for k in self._notified if f":{mid}:" not in f"{k}:"
                }
        self._save()

    # --- verificação --------------------------------------------------------------------

    def coordinators(self) -> list[IngressoCoordinator]:
        return [
            e.runtime_data
            for e in self.hass.config_entries.async_entries(DOMAIN)
            if e.state is ConfigEntryState.LOADED and e.runtime_data.data
        ]

    def known_movies(self) -> list[dict[str, Any]]:
        """Todos os filmes que a integração conhece agora (cinemas + cidade)."""
        seen: dict[str, dict[str, Any]] = {}
        for c in self.coordinators():
            for m in [
                *c.data.movies.values(),
                *c.data.now_playing_city,
                *c.data.coming_soon,
            ]:
                seen.setdefault(m["id"], m)
        return list(seen.values())

    def status(self, item: dict[str, Any]) -> dict[str, Any]:
        """Onde e quando o filme do item está passando (para descrição, card e voz)."""
        movie = next(
            (m for m in self.known_movies() if m["id"] == item.get("movie_id")), None
        )
        now = dt_util.now()
        fmt = (item.get("format") or "").upper()
        theaters = []
        for c in self.coordinators():
            sessions = [
                s
                for s in c.data.upcoming(now)
                if s["movie_id"] == item.get("movie_id")
                and (not fmt or fmt in (f.upper() for f in s["formats"]))
            ]
            if sessions:
                first = sessions[0]
                theaters.append(
                    {
                        "theater": c.data.theater.get("name"),
                        "next": first["start"].isoformat(),
                        "time": f"{first['start']:%H:%M}",
                        "day": first["start"].date().isoformat(),
                        "formats": first["formats"],
                        "url": first["url"],
                        "count": len(sessions),
                    }
                )
        theaters.sort(key=lambda t: t["next"])
        return {"movie": movie, "theaters": theaters}

    def describe(self, item: dict[str, Any]) -> str:
        """Linha curta de status em pt-BR."""
        st = self.status(item)
        movie = st["movie"]
        if not movie:
            return "Ainda não anunciado na Ingresso.com; aviso quando aparecer."
        parts = []
        today = dt_util.now().date().isoformat()
        if movie.get("premiere") and movie["premiere"] > today:
            parts.append(f"estreia {_br(movie['premiere'])}")
        if movie.get("presale"):
            parts.append("pré-venda aberta")
        for t in st["theaters"][:3]:
            when = "hoje" if t["day"] == today else _br(t["day"])
            parts.append(f"{t['theater']}: {when} {t['time']}")
        if not st["theaters"]:
            parts.append(
                "sem sessões nos seus cinemas"
                + (f" em {item['format']}" if item.get("format") else "")
            )
        text = " · ".join(parts)
        return text[:1].upper() + text[1:]

    @callback
    def async_check(self, silent: str | None = None) -> None:
        """Resolve títulos e dispara os avisos novos (cada um uma vez só)."""
        known = self.known_movies()
        if not known:
            return
        today = dt_util.now().date()
        changed = False
        for item in self.items:
            if item["status"] != "needs_action":
                continue
            if not item.get("movie_id"):
                movie = match_movie(item["summary"], known)
                if not movie:
                    continue
                item["movie_id"] = movie["id"]
                changed = True
            st = self.status(item)
            movie = st["movie"]
            if not movie:
                continue
            mid = movie["id"]
            self._silent = item["uid"] == silent
            if movie.get("presale"):
                changed |= self._fire(
                    f"pre_venda:{mid}",
                    "pre_venda",
                    movie,
                    f"Pré-venda aberta: {movie['title']}",
                )
            if movie.get("premiere") and date.fromisoformat(movie["premiere"]) == today:
                changed |= self._fire(
                    f"estreia:{mid}:{today}",
                    "estreia",
                    movie,
                    f"{movie['title']} estreia hoje",
                )
            for t in st["theaters"]:
                fmt = item.get("format")
                key = f"sessoes:{mid}:{t['theater']}" + (f":{fmt}" if fmt else "")
                when = "hoje" if t["day"] == today.isoformat() else _br(t["day"])
                msg = (
                    f"{movie['title']}{f' em {fmt}' if fmt else ''} no {t['theater']}: "
                    f"{when} às {t['time']} ({t['count']} sessões)"
                )
                changed |= self._fire(
                    key, "formato" if fmt else "sessoes", movie, msg, **t
                )
        if changed:
            self._save()

    def _fire(
        self, key: str, kind: str, movie: dict[str, Any], message: str, **extra: Any
    ) -> bool:
        if key in self._notified:
            return False
        self._notified.add(key)
        if self._silent:
            return True
        self.hass.bus.async_fire(
            EVENT_WATCHLIST,
            {
                "tipo": kind,
                "filme": movie["title"],
                "movie_id": movie["id"],
                "mensagem": message,
                "poster": movie.get("poster"),
                "link": extra.get("url") or movie.get("url"),
                "cinema": extra.get("theater"),
                "inicio": extra.get("next"),
            },
        )
        return True
