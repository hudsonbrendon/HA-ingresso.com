<p align="center">
  <img src="custom_components/ingresso/brand/logo@2x.png" alt="Ingresso.com" height="128">
</p>

# Ingresso.com para Home Assistant

[![Tests](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/tests.yml/badge.svg)](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/tests.yml)
[![Hassfest](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/hassfest.yml/badge.svg)](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/hassfest.yml)
[![HACS](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/validate.yml/badge.svg)](https://github.com/hudsonbrendon/HA-ingresso.com/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/hudsonbrendon/HA-ingresso.com?sort=semver)](https://github.com/hudsonbrendon/HA-ingresso.com/releases)
[![Downloads](https://img.shields.io/github/downloads/hudsonbrendon/HA-ingresso.com/total)](https://github.com/hudsonbrendon/HA-ingresso.com/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.3.0%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![License](https://img.shields.io/github/license/hudsonbrendon/HA-ingresso.com)](LICENSE)

Programação completa dos cinemas da [Ingresso.com](https://www.ingresso.com/) no Home Assistant: filmes em cartaz, sessões do dia com horário, sala, formato (DUB/LEG/3D/D-BOX…), preço e link de compra, pré-venda, estreias da semana, calendário de sessões e um card próprio pro dashboard.

Usa a API pública de conteúdo da Ingresso.com (sem login). Um cinema por entrada; configure quantos quiser.

## Instalação

[![Abrir no HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=hudsonbrendon&repository=HA-ingresso.com&category=integration)
[![Adicionar integração](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ingresso)

- **HACS / Marketplace**: adicione `https://github.com/hudsonbrendon/HA-ingresso.com` como repositório de integração, instale e reinicie.
- **Manual**: copie `custom_components/ingresso` para o `custom_components` do HA e reinicie.

## Configuração

Configurações → Dispositivos e serviços → Adicionar integração → **Ingresso.com** → escolha a cidade e o cinema. Repita para cada cinema.

Opções: intervalo de atualização (padrão 30 min). Se a Ingresso.com recadastrar o cinema com outro ID, a integração encontra o novo pelo nome e se corrige sozinha.

## Entidades

Por cinema (dispositivo com o nome do cinema):

| Entidade | Descrição |
|---|---|
| `sensor.<cinema>_filmes_em_cartaz` | Filmes com sessão daqui pra frente. Atributos: endereço, telefones, latitude/longitude (aparece no mapa), datas com programação e `data` no formato do upcoming-media-card |
| `sensor.<cinema>_sessoes_hoje` | Sessões do dia, com lista completa (horário, filme, sala, formatos, preço, link, se já passou) |
| `sensor.<cinema>_sessoes_restantes_hoje` | Sessões que ainda vão começar hoje |
| `sensor.<cinema>_proxima_sessao` | Horário da próxima sessão (timestamp) + filme, sala, formatos, preço, link e pôster |
| `sensor.<cinema>_menor_preco` / `_maior_preco` | Faixa de preço das próximas sessões (R$) |
| `sensor.<cinema>_filmes_em_pre_venda` | Filmes em pré-venda |
| `sensor.<cinema>_ocupacao_da_proxima_sessao` / `_assentos_livres_na_proxima_sessao` | Lotação real da próxima sessão (% e cadeiras livres, inclusive acessíveis) |
| `sensor.<cinema>_sessoes_lotando_hoje` | Sessões de hoje com 80% ou mais ocupado |
| `sensor.<cinema>_menor_meia_entrada_hoje` | Meia-entrada mais barata de hoje (R$, com taxa) |
| `sensor.<cinema>_dias_com_programacao` / `_salas` | Diagnóstico |
| `binary_sensor.<cinema>_sessao_em_andamento` | Alguma sessão rolando agora |
| `binary_sensor.<cinema>_tem_sessao_hoje` | Ainda há sessões hoje |
| `binary_sensor.<cinema>_pre_venda` | Algum filme em pré-venda |
| `calendar.<cinema>_programacao` | Cada sessão é um evento (sala, preço, link) |
| `button.<cinema>_atualizar` | Atualiza na hora |

Por cidade (dispositivo **Ingresso.com &lt;cidade&gt;**, criado uma vez por cidade):

| Entidade | Descrição |
|---|---|
| `sensor.ingresso_com_<cidade>_em_cartaz_na_cidade` | Filmes em cartaz em todos os cinemas da cidade |
| `sensor.ingresso_com_<cidade>_em_breve` | Estreias dos próximos 60 dias |
| `sensor.ingresso_com_<cidade>_estreias_da_semana` | Estreias dos próximos 7 dias |
| `sensor.ingresso_com_<cidade>_proxima_estreia` | Data da próxima estreia + filmes |
| `calendar.ingresso_com_<cidade>_estreias` | Estreias como eventos de dia inteiro |
| `todo.ingresso_com_<cidade>_lista_de_interesse` | Lista de interesse: filmes que você quer ver (até os ainda não anunciados). Escreva `Filme (D-BOX)` pra acompanhar só um formato. A descrição de cada item mostra estreia, pré-venda e onde/quando passa |

Lotação e tipos de ingresso vêm da API de reservas da Ingresso.com (`api.ingresso.com/v1`, pública): para as sessões de hoje a cada atualização; para os outros dias, sob demanda.

## Eventos

- `ingresso_lista_de_interesse` — `tipo` (`pre_venda`, `estreia`, `sessoes`, `formato`), `filme`, `mensagem` pronta, `cinema`, `inicio`, `link`, `poster`. Cada aviso sai uma vez só (fica salvo entre reinícios).
- `ingresso_programacao` — `cinema`, `entraram`, `sairam`: filmes que entraram ou saíram da programação.

## Ações

- `ingresso.get_schedule` — filmes e sessões de um dia (`entity_id` de qualquer entidade do cinema, `date` opcional, `movie` opcional). Responde com o cinema, os dias disponíveis e cada filme com suas sessões.
- `ingresso.get_movies` — filmes em cartaz na cidade e estreias (`days` à frente).
- `ingresso.get_session` — uma sessão ao vivo: assentos livres/ocupados, mapa da sala e tipos de ingresso (inteira, meia, meias de parceiros, taxa).
- `ingresso.compare` — um filme em todos os seus cinemas, com a sessão mais cedo e a mais barata.
- `ingresso.watch` / `ingresso.unwatch` — põe ou tira um filme da lista de interesse (`format` opcional).
- `ingresso.get_summary` — frase pronta da programação de hoje (de um cinema ou de todos), pra Alexa/notificação.

```yaml
action: ingresso.get_schedule
data:
  entity_id: sensor.cinemark_natal_filmes_em_cartaz
  date: "2026-12-05"
  movie: Duna
response_variable: programacao
```

## Card

A integração já registra o `custom:ingresso-card` (sem instalar nada no HACS):

```yaml
# Programação do cinema: dias, filtro por formato, lotação em cada horário,
# toque no horário = mapa de assentos + inteira/meia + Comprar; comparar cinemas;
# acompanhar filme; trailer, sinopse/elenco ao tocar no pôster, mapa e telefone.
type: custom:ingresso-card
entity: sensor.cinemark_natal_filmes_em_cartaz

# Estreias, em cartaz na cidade e Minha lista (abas); estrela nos pôsteres acompanha o filme
type: custom:ingresso-card
entity: sensor.ingresso_com_natal_em_breve
```

O atributo `data` continua compatível com o [upcoming-media-card](https://github.com/custom-cards/upcoming-media-card).

## Voz (Alexa)

`ingresso.get_summary` devolve um texto pronto. Exemplo de script para uma rotina da Alexa (via ponte Matter):

```yaml
sequence:
  - delay: 5
  - action: ingresso.get_summary
    response_variable: r
  - action: notify.send_message
    target:
      entity_id: notify.echo_falar
    data:
      message: "{{ r.texto }}"
```

## Exemplo de automação

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.cinemark_natal_pre_venda
    to: "on"
actions:
  - action: notify.notify
    data:
      message: "Pré-venda aberta: {{ state_attr('binary_sensor.cinemark_natal_pre_venda', 'filmes') | join(', ') }}"
```

## Atualizando da 3.x

A 4.0 reescreve a integração. As entradas existentes migram sozinhas e o sensor de filmes mantém o histórico. A ação antiga `get_movies` (que gravava `ingresso.service_result`) agora responde direto com os filmes da cidade.

## Licença

MIT — veja [LICENSE](LICENSE). Dados fornecidos pela Ingresso.com.
