"""Lógica pura com respostas reais da API (recortadas): `python3 -I tests/test_logic.py` ou pytest."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import types
from datetime import date, timedelta

HERE = os.path.dirname(__file__)
PKG = os.path.join(HERE, "..", "custom_components", "ingresso")
pkg = types.ModuleType("ingresso")
pkg.__path__ = [PKG]
sys.modules["ingresso"] = pkg
for name in ("const", "logic"):
    spec = importlib.util.spec_from_file_location(
        f"ingresso.{name}", os.path.join(PKG, f"{name}.py")
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"ingresso.{name}"] = mod
    spec.loader.exec_module(mod)
logic = sys.modules["ingresso.logic"]


def fixture(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return json.load(f)


def test_build_schedule():
    sched = logic.build_schedule(fixture("sessions.json"))
    sessions = sched["sessions"]
    assert sessions and len(sched["dates"]) == 2
    assert sessions == sorted(sessions, key=lambda s: s["start"])
    s = sessions[0]
    assert s["start"].tzinfo is not None
    movie = sched["movies"][s["movie_id"]]
    assert s["end"] - s["start"] == timedelta(minutes=movie["duration"])
    assert "2D" not in s["formats"]  # "Normal" é o padrão e fica de fora
    assert isinstance(s["price"], float) and s["url"].startswith(
        "https://checkout.ingresso.com"
    )
    assert movie["poster"].startswith("https://") and movie["rating"]
    out = logic.session_out(s)
    json.dumps(out)
    assert out["time"] == f"{s['start']:%H:%M}"


def test_enrich_fills_only_missing():
    sched = logic.build_schedule(fixture("sessions.json"))
    mid, info = next(iter(sched["movies"].items()))
    assert info["synopsis"] is None  # a programação não traz sinopse
    url = info["url"]
    logic.enrich(
        sched["movies"],
        {
            mid: {
                "id": mid,
                "title": "Outro",
                "synopsis": "S",
                "cast": "C",
                "siteURL": "x",
            }
        },
    )
    assert info["synopsis"] == "S" and info["cast"] == "C"
    assert info["url"] == url and info["title"] != "Outro"  # o que já existe fica


def test_upcoming_media_format():
    movies = list(logic.build_schedule(fixture("sessions.json"))["movies"].values())
    data = logic.upcoming_media(movies, theater="X")
    assert data[0]["title_default"] == "$title"
    assert data[1]["title"] == movies[0]["title"] and data[1]["theater"] == "X"
    json.dumps(data)


def test_coming_soon_window():
    items = fixture("coming_soon.json")
    first = min(date.fromisoformat(i["premiereDate"]["localDate"][:10]) for i in items)
    out = logic.coming_soon(items, first, 0)
    assert out and all(m["premiere"] == first.isoformat() for m in out)
    assert logic.coming_soon(items, first + timedelta(days=3650), 30) == []


def test_match_theater_when_id_changes():
    theaters = fixture("theaters.json")
    t = theaters[0]
    assert logic.match_theater(theaters, None, t["urlKey"]) is t
    # nome salvo na entrada antiga, com acento/caixa diferentes
    assert logic.match_theater(theaters, t["name"].upper(), None) is t
    assert logic.match_theater(theaters, "Cinema Inexistente", "nao-existe") is None


def test_seat_summary():
    raw = fixture("seats.json")
    seats = [x for line in raw["lines"] for x in line["seats"]]
    out = logic.seat_summary(raw, with_map=True)
    assert out["total"] == len(seats)
    assert out["free"] == sum(x["status"] == "Available" for x in seats)
    assert out["free"] + out["occupied"] == out["total"]
    assert 0 <= out["pct"] <= 100
    assert len(out["map"][0][0]) == 4
    assert out["screen"] in ("top", "bottom")
    assert sum(len(row) for row in out["map"]) == len(seats)  # fileiras pelo campo `line`
    assert "map" not in logic.seat_summary(raw)
    assert logic.seat_summary({"lines": []}) is None


def test_tickets_and_half_price():
    tickets = logic.ticket_summary(fixture("tickets.json"))
    names = [t["name"] for t in tickets]
    assert "Inteira" in names and all(
        t["total"] > 0 for t in tickets
    )  # voucher R$ 0 fica de fora
    inteira = next(t for t in tickets if t["name"] == "Inteira")
    assert logic.half_price(tickets) < inteira["total"]
    assert logic.half_price([]) is None


def test_match_movie_and_format():
    movies = [
        {"id": "1", "title": "Duna - Parte 3"},
        {"id": "2", "title": "Enfeitiçadas: Bem-Vindos A Hexe"},
    ]
    assert logic.match_movie("duna parte 3", movies)["id"] == "1"
    assert logic.match_movie("enfeiticadas", movies)["id"] == "2"
    assert logic.match_movie("2", movies)["id"] == "2"
    assert logic.match_movie("Avatar 4", movies) is None
    assert logic.split_format("Duna - Parte 3 (d-box)", {"D-BOX", "3D"}) == (
        "Duna - Parte 3",
        "D-BOX",
    )
    assert logic.split_format("Filme (Relançamento)", {"D-BOX"}) == (
        "Filme (Relançamento)",
        None,
    )


def test_day_label():
    today = date(2026, 12, 1)
    assert logic.day_label(today, today) == "Hoje"
    assert logic.day_label(date(2026, 12, 2), today) == "Amanhã"
    assert logic.day_label(date(2026, 12, 3), today) == "qui 03/12"


if __name__ == "__main__":
    for fn in [v for k, v in dict(globals()).items() if k.startswith("test_")]:
        fn()
    print("ok")
