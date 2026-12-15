"""Funzioni di appoggio dei tool cliente basati sul server MCP cliente-insight.

Il server MCP identifica il cliente con due formati dello stesso codice:
- `codice_soggetto`: intero (es. 5100001)
- `codice_cliente_num`: stringa con i decimali, come è scritta nelle tabelle del profilo di
  dialogo (es. "5100001.0000000000")

Nello stato del grafo il codice cliente è la variabile `codice_cliente`, quindi qui viene
normalizzato nei due formati prima di chiamare i tool.

Con `client_data_source = "mcp"` ai tool sul cliente viene passato anche il `cdagente`
del consulente: il server risponde solo se il cliente è nel suo perimetro.

`McpClienteInsightClient` è il mock locale (nova_deluxe/mock/mcp_cliente_insight.py),
con interfaccia `call_tool(nome, arguments)`.
"""

import logging

from nova_deluxe.mock.mcp_cliente_insight import McpClienteInsightClient

logger = logging.getLogger('nova_core_logger')

CODICE_CLIENTE_DECIMALS = "0000000000"


def codice_soggetto_from_codice_cliente(codice_cliente) -> int:
    """Converte il codice_cliente dello stato nel `codice_soggetto` intero atteso dal server MCP."""

    if isinstance(codice_cliente, (list, tuple)):
        raise ValueError(
            "Il cliente non è univoco (più omonimi): impossibile determinare il codice soggetto"
        )
    if codice_cliente is None or str(codice_cliente).strip() == "":
        raise ValueError("Codice cliente (codice_cliente) mancante")

    return int(float(str(codice_cliente).strip().replace(",", ".")))


def codice_cliente_num_from_codice_cliente(codice_cliente) -> str:
    """Converte il codice_cliente dello stato nel `codice_cliente_num` con decimali usato nelle tabelle del profilo di dialogo."""

    return f"{codice_soggetto_from_codice_cliente(codice_cliente)}.{CODICE_CLIENTE_DECIMALS}"


def cdagente_from_state(user_cdagente) -> int:
    """Converte il cdagente dell'utente (consulente) nell'intero atteso dal server MCP."""

    if user_cdagente is None or str(user_cdagente).strip() == "":
        raise ValueError("Codice utente (cdagente) mancante")

    return int(float(str(user_cdagente).strip()))


def _con_visibilita(arguments: dict, user_cdagente) -> dict:
    """Aggiunge il cdagente del consulente per il controllo di visibilità lato server MCP."""

    arguments["cdagente"] = cdagente_from_state(user_cdagente)
    return arguments


class ClienteNonTrovato(str):
    """Stringa "... non trovato" della ricerca cliente, con in più i clienti dal
    nome simile proposti dal server MCP (`simili`), da far confermare all'utente.

    Resta una stringa per compatibilità con chi controlla "non trovato" nel risultato.
    """

    def __new__(cls, nome: str, cognome: str, simili: list = None):
        simili = simili or []
        testo = f"Cliente {nome} {cognome} non trovato"
        if simili:
            testo += ". Clienti con nome simile nel portafoglio: " + ", ".join(
                f"{c['nome']} {c['cognome']}" for c in simili
            )
        obj = super().__new__(cls, testo)
        obj.simili = simili
        return obj


def cerca_cliente_fun(nome: str, cognome: str, user_cdagente):
    """Ricerca del cliente nel perimetro del consulente, con lo stesso formato della
    ricerca cliente dell app consulente: {"codice_cliente": ...} se univoco, lista di {"birth", "codice_cliente"}
    se ci sono omonimi, stringa "... non trovato" (`ClienteNonTrovato`, con gli
    eventuali clienti dal nome simile) se non ci sono clienti.
    """

    logger.debug(f"Calling MCP tool cerca_cliente with nome {nome}, cognome {cognome}, cdagente {user_cdagente}")

    result = McpClienteInsightClient().call_tool(
        "cerca_cliente",
        {"cdagente": cdagente_from_state(user_cdagente), "nome": nome, "cognome": cognome},
    )
    clienti = result.get("clienti") or []

    if result.get("status") == "suggerimenti":
        # mai selezionati in automatico: il nome simile va confermato dall'utente
        return ClienteNonTrovato(nome, cognome, [
            {"nome": (c.get("nome") or "").title(), "cognome": (c.get("cognome") or "").title(),
             "data_nascita": c.get("data_nascita")}
            for c in result.get("suggerimenti") or []
        ])
    if result.get("status") != "ok" or not clienti:
        return ClienteNonTrovato(nome, cognome)
    if len(clienti) == 1:
        return {"codice_cliente": str(clienti[0]["codice_soggetto"])}
    return [
        {"birth": c.get("data_nascita") or "data di nascita non disponibile", "codice_cliente": str(c["codice_soggetto"])}
        for c in clienti
    ]


def get_target_market_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_target_market with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_target_market", _con_visibilita({"codice_cliente_num": codice_cliente_num_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_bisogni_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_ultimo_profilo with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_ultimo_profilo", _con_visibilita({"codice_cliente_num": codice_cliente_num_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_anagrafica_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_anagrafica_cliente with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_anagrafica_cliente", _con_visibilita({"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_brief_cliente_fun(codice_cliente, user_cdagente) -> dict:
    logger.debug(f"Calling MCP tool get_brief_cliente with codice_cliente {codice_cliente}")

    # il brief MCP controlla sempre la visibilità: cdagente è obbligatorio
    return McpClienteInsightClient().call_tool(
        "get_brief_cliente",
        {"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente), "cdagente": cdagente_from_state(user_cdagente)},
    )


def get_portafoglio_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_portafoglio_cliente with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_portafoglio_cliente", _con_visibilita({"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_alert_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_alert_cliente with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_alert_cliente", _con_visibilita({"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_nbo_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_nbo with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_nbo", _con_visibilita({"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def get_campagne_attive_cliente_fun(codice_cliente, user_cdagente=None) -> dict:
    logger.debug(f"Calling MCP tool get_campagne_attive with codice_cliente {codice_cliente}")

    return McpClienteInsightClient().call_tool(
        "get_campagne_attive", _con_visibilita({"codice_soggetto": codice_soggetto_from_codice_cliente(codice_cliente)}, user_cdagente)
    )


def _filtro_cliente(arguments: dict, codice_cliente) -> dict:
    """Con il codice_cliente il filtro sul cliente lo fa il server MCP, non l'LLM sull'agenda completa.

    Il parametro è aggiunto solo se valorizzato, per compatibilità con le versioni del
    server senza filtro.
    """

    if codice_cliente not in (None, ""):
        arguments["codice_soggetto"] = codice_soggetto_from_codice_cliente(codice_cliente)
    return arguments


def get_appuntamenti_settimana_fun(user_cdagente, data_riferimento: str = None, codice_cliente=None) -> dict:
    logger.debug(
        f"Calling MCP tool get_appuntamenti_settimana with cdagente {user_cdagente}, "
        f"data_riferimento {data_riferimento} and codice_cliente {codice_cliente}"
    )

    return McpClienteInsightClient().call_tool(
        "get_appuntamenti_settimana",
        _filtro_cliente(
            {
                "cdagente": cdagente_from_state(user_cdagente),
                "data_riferimento": data_riferimento,
            },
            codice_cliente,
        ),
    )


def get_appuntamenti_passati_fun(
    user_cdagente, data_da: str = None, data_a: str = None, codice_cliente=None
) -> dict:
    logger.debug(
        f"Calling MCP tool get_appuntamenti_passati with cdagente {user_cdagente}, "
        f"data_da {data_da}, data_a {data_a}, codice_cliente {codice_cliente}"
    )

    return McpClienteInsightClient().call_tool(
        "get_appuntamenti_passati",
        _filtro_cliente(
            {
                "cdagente": cdagente_from_state(user_cdagente),
                "data_da": data_da,
                "data_a": data_a,
            },
            codice_cliente,
        ),
    )


def get_appuntamenti_futuri_fun(
    user_cdagente, data_da: str = None, data_a: str = None, codice_cliente=None
) -> dict:
    logger.debug(
        f"Calling MCP tool get_appuntamenti_futuri with cdagente {user_cdagente}, "
        f"data_da {data_da}, data_a {data_a}, codice_cliente {codice_cliente}"
    )

    return McpClienteInsightClient().call_tool(
        "get_appuntamenti_futuri",
        _filtro_cliente(
            {
                "cdagente": cdagente_from_state(user_cdagente),
                "data_da": data_da,
                "data_a": data_a,
            },
            codice_cliente,
        ),
    )


def cerca_clienti_portafoglio_fun(user_cdagente, **filtri) -> dict:
    """Ricerca sul portafoglio del consulente: passa al server solo i filtri valorizzati,
    per gli altri valgono i default del tool MCP."""

    arguments = {k: v for k, v in filtri.items() if v not in (None, "", False)}
    arguments["cdagente"] = cdagente_from_state(user_cdagente)
    logger.debug(f"Calling MCP tool cerca_clienti_portafoglio with arguments {arguments}")

    return McpClienteInsightClient().call_tool("cerca_clienti_portafoglio", arguments)


def get_campagne_portafoglio_fun(user_cdagente) -> dict:
    logger.debug(f"Calling MCP tool get_campagne_portafoglio with cdagente {user_cdagente}")

    return McpClienteInsightClient().call_tool(
        "get_campagne_portafoglio", {"cdagente": cdagente_from_state(user_cdagente)}
    )
