"""Transformação pura das respostas da API (sem Home Assistant, testável com stdlib)."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

from .const import DEFAULT_DURATION

WEEKDAYS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


def parse_dt(value: str | None) -> datetime | None:
    """ISO 8601 da API (com offset) → datetime aware."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _image(movie: dict[str, Any], kind: str) -> str | None:
    return next(
        (i["url"] for i in movie.get("images") or [] if i.get("type") == kind), None
    )


def _duration(movie: dict[str, Any]) -> int | None:
    raw = str(movie.get("duration") or "").strip()
    return int(raw) if raw.isdigit() and int(raw) > 0 else None


def _text(value: Any) -> str | None:
    value = (value or "").strip() if isinstance(value, str) else value
    return value or None


def movie_info(m: dict[str, Any]) -> dict[str, Any]:
    """Filme no formato enxuto que a integração expõe (atributos, serviços e card)."""
    rating = m.get("ratingDetails") or {}
    premiere = parse_dt((m.get("premiereDate") or {}).get("localDate"))
    trailer = next(
        (
            t["url"]
            for t in m.get("trailers") or []
            if t.get("type") == "YouTube" and t.get("url")
        ),
        None,
    )
    return {
        "id": str(m.get("id")),
        "title": m.get("title"),
        "original_title": _text(m.get("originalTitle")),
        "poster": _image(m, "PosterPortrait"),
        "fanart": _image(m, "PosterHorizontal") or _text(m.get("imageFeatured")),
        "trailer": trailer,
        "genres": m.get("genres") or [],
        "duration": _duration(m),
        "rating": _text(m.get("contentRating")),
        "rating_label": rating.get("label"),
        "rating_color": rating.get("color"),
        "rating_descriptors": m.get("ratingDescriptors") or [],
        "synopsis": _text(m.get("synopsis")),
        "director": _text(m.get("director")),
        "cast": _text(m.get("cast")),
        "distributor": _text(m.get("distributor")),
        "country": _text(m.get("countryOrigin")),
        "year": m.get("releaseYear"),
        "premiere": premiere.date().isoformat() if premiere else None,
        "presale": bool(m.get("inPreSale")),
        "url": m.get("siteURLByTheater") or m.get("siteURL"),
    }


def enrich(
    movies: dict[str, dict[str, Any]], details: dict[str, dict[str, Any]]
) -> None:
    """Completa (in place) o que a programação não traz (sinopse, elenco, estreia...)."""
    for mid, info in movies.items():
        if raw := details.get(mid):
            full = movie_info(raw)
            for key, value in full.items():
                if info.get(key) in (None, "", []) and value not in (None, "", []):
                    info[key] = value


def day_label(day: date, today: date) -> str:
    """'Hoje', 'Amanhã' ou 'qua 03/12'."""
    if day == today:
        return "Hoje"
    if day == today + timedelta(days=1):
        return "Amanhã"
    return f"{WEEKDAYS[day.weekday()]} {day:%d/%m}"


def build_schedule(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Programação da API (dia → filme → sala → sessão) → filmes + sessões planas."""
    movies: dict[str, dict[str, Any]] = {}
    sessions: list[dict[str, Any]] = []
    dates: list[dict[str, Any]] = []
    for day in days:
        dates.append({"date": day["date"], "types": day.get("sessionTypes") or []})
        for m in day.get("movies") or []:
            info = movies.setdefault(str(m["id"]), movie_info(m))
            duration = info["duration"] or DEFAULT_DURATION
            for room in m.get("rooms") or []:
                for s in room.get("sessions") or []:
                    start = parse_dt(
                        (s.get("realDate") or s.get("date") or {}).get("localDate")
                    )
                    if start is None:
                        continue
                    types = s.get("types") or []
                    sessions.append(
                        {
                            "id": str(s.get("id")),
                            "start": start,
                            "end": start + timedelta(minutes=duration),
                            "movie_id": info["id"],
                            "title": info["title"],
                            "room": s.get("room") or room.get("name"),
                            # "Normal" (2D) é o padrão; só vale mostrar o que foge dele.
                            "formats": [
                                t.get("alias") or t.get("name")
                                for t in types
                                if t.get("name") != "Normal"
                            ],
                            "price": s.get("price"),
                            "sector": s.get("defaultSector"),
                            "url": s.get("siteURL"),
                            "enabled": s.get("enabled", True),
                            "block_message": _text(s.get("blockMessage")),
                        }
                    )
    sessions.sort(key=lambda s: (s["start"], s["title"] or ""))
    if not dates and sessions:
        dates = [
            {"date": d, "types": []}
            for d in sorted({s["start"].date().isoformat() for s in sessions})
        ]
    return {"movies": movies, "sessions": sessions, "dates": dates}


def session_out(s: dict[str, Any]) -> dict[str, Any]:
    """Sessão serializável (atributos/serviços)."""
    return {
        **s,
        "start": s["start"].isoformat(),
        "end": s["end"].isoformat(),
        "time": f"{s['start']:%H:%M}",
    }


def upcoming_media(movies: list[dict[str, Any]], **extra: Any) -> list[dict[str, Any]]:
    """Atributo `data` no formato do upcoming-media-card (1º item = padrões de linha)."""
    head = {
        "title_default": "$title",
        "line1_default": "$genres",
        "line2_default": "$rating - $runtime",
        "line3_default": "$studio",
        "line4_default": "$release",
        "icon": "mdi:ticket-confirmation",
    }
    return [
        head,
        *(
            {
                "title": m["title"],
                "poster": m["poster"],
                "fanart": m["fanart"] or m["poster"],
                "genres": ", ".join(m["genres"]),
                "runtime": m["duration"] or "",
                "rating": m["rating"] or "",
                "studio": m["distributor"] or "",
                "release": "$date",
                "airdate": m["premiere"] or "",
                "synopsis": m["synopsis"] or "",
                "summary": m["synopsis"] or "",
                "director": m["director"] or "",
                "cast": m["cast"] or "",
                "trailer": m["trailer"] or "",
                "deep_link": m["url"] or "",
                "ticket": m["url"] or "",
                "flag": m["presale"],
                **extra,
            }
            for m in movies
        ),
    ]


def coming_soon(
    items: list[dict[str, Any]], today: date, days: int
) -> list[dict[str, Any]]:
    """Estreias de hoje até `days` dias, por data."""
    limit = today + timedelta(days=days)
    out = [
        info
        for info in map(movie_info, items)
        if info["premiere"] and today <= date.fromisoformat(info["premiere"]) <= limit
    ]
    return sorted(out, key=lambda m: (m["premiere"], m["title"] or ""))


def _norm(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def match_theater(
    theaters: list[dict[str, Any]], name: str | None, url_key: str | None
) -> dict[str, Any] | None:
    """Acha o cinema na lista da cidade quando o ID dele mudou (pelo urlKey ou nome)."""
    for t in theaters:
        if url_key and t.get("urlKey") == url_key:
            return t
    target = _norm(name)
    return next(
        (t for t in theaters if target and _norm(t.get("name")) == target), None
    )


def theater_summary(t: dict[str, Any]) -> dict[str, Any]:
    """Dados de contato/localização do cinema."""
    geo = t.get("geolocation") or {}
    return {
        "theater_id": t.get("id"),
        "nome": t.get("name"),
        "rede": t.get("corporation"),
        "cor": t.get("corporationAvatarBackground"),
        "logo": next(
            (i["url"] for i in t.get("images") or [] if i.get("type") == "Logo"), None
        ),
        "endereco": ", ".join(
            p
            for p in (t.get("address"), t.get("number"), t.get("addressComplement"))
            if p
        ),
        "bairro": t.get("neighborhood"),
        "cidade": f"{t.get('cityName')} - {t.get('uf')}",
        "telefones": t.get("telephones") or [],
        "latitude": geo.get("lat"),
        "longitude": geo.get("lng"),
        "link": (t.get("siteURL") or "").split("&ing_")[0] or None,
    }


SEAT_TYPES = {
    "Regular": "R",
    "Companion": "C",
    "Obese": "O",
    "Disability": "D",
    "ReducedMobility": "M",
}


def seat_summary(
    raw: dict[str, Any] | None, with_map: bool = False
) -> dict[str, Any] | None:
    """Mapa de assentos → livres/ocupados/% (e o mapa compacto, se pedido)."""
    lines = (raw or {}).get("lines") or []
    seats = [seat for line in lines for seat in line.get("seats") or []]
    if not seats:
        return None
    free = [x for x in seats if x.get("status") == "Available"]
    out: dict[str, Any] = {
        "total": len(seats),
        "free": len(free),
        "occupied": len(seats) - len(free),
        "pct": round(100 * (len(seats) - len(free)) / len(seats)),
        "accessible_free": sum(
            x.get("type") in ("Disability", "ReducedMobility") for x in free
        ),
    }
    if with_map:
        # Fileira pelo campo `line` de cada cadeira (o agrupamento da API nem sempre bate);
        # cada cadeira = [coluna, rótulo, livre?, tipo]; o card desenha a grade pelas colunas.
        rows: dict[int, list[list[Any]]] = {}
        for x in seats:
            rows.setdefault(x.get("line") or 0, []).append(
                [
                    x.get("column"),
                    x.get("label"),
                    x.get("status") == "Available",
                    SEAT_TYPES.get(x.get("type"), "X"),
                ]
            )
        out["map"] = [sorted(rows[k], key=lambda c: c[0] or 0) for k in sorted(rows)]
        # A tela fica do lado do `stage`: depois da última fileira = embaixo.
        stage = ((raw or {}).get("stage") or {}).get("upperLeft") or {}
        out["screen"] = (
            "bottom" if (stage.get("line") or -1) > max(rows, default=0) else "top"
        )
    return out


def ticket_summary(raw: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Tipos de ingresso vendáveis (total já com taxa de serviço)."""
    return [
        {
            "name": t.get("name"),
            "total": round(t.get("total") or 0, 2),
            "price": round(t.get("price") or 0, 2),
            "service": round(t.get("service") or 0, 2),
        }
        for t in (raw or {}).get("default") or []
        if (t.get("total") or 0) > 0
    ]


def half_price(tickets: list[dict[str, Any]]) -> float | None:
    """Menor meia-entrada da lista."""
    halves = [t["total"] for t in tickets if "meia" in (t["name"] or "").casefold()]
    return min(halves) if halves else None


def match_movie(query: str, movies: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Filme pelo ID, título exato (sem acento/caixa) ou trecho do título."""
    target = _norm(query)
    if not target:
        return None
    for m in movies:
        if query == m.get("id") or _norm(m.get("title")) == target:
            return m
    return next((m for m in movies if target in _norm(m.get("title"))), None)


def split_format(summary: str, formats: set[str]) -> tuple[str, str | None]:
    """'Duna - Parte 3 (D-BOX)' → ('Duna - Parte 3', 'D-BOX'), se o formato existir."""
    m = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", summary or "")
    if m and m.group(2).strip().upper() in {f.upper() for f in formats}:
        return m.group(1).strip(), m.group(2).strip().upper()
    return (summary or "").strip(), None
