"""Constantes da integração Ingresso.com."""

from __future__ import annotations

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "ingresso"
ATTRIBUTION = "Dados fornecidos por Ingresso.com"

API_URL = "https://api-content.ingresso.com/v0"
SITE_URL = "https://www.ingresso.com"

CONF_CITY_ID = "city_id"
CONF_CITY_NAME = "city_name"
CONF_PARTNERSHIP = "partnership"
CONF_THEATER = "theater"
CONF_THEATER_NAME = "theater_name"
CONF_THEATER_URL_KEY = "theater_url_key"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PARTNERSHIP = "encora"
DEFAULT_SCAN_INTERVAL = 30  # minutos; a programação muda poucas vezes por dia

# Janela do "Em breve": estreias além disso poluem a lista (a API devolve até 2 anos).
COMING_SOON_DAYS = 60
# Sessão sem duração informada (eventos, shows) ocupa esse tempo no calendário.
DEFAULT_DURATION = 120

STATIC_URL = "/ingresso_static"
CARD_FILE = "ingresso-card.js"
