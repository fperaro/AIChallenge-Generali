"""
Mock del server MCP `cliente-insight`.

Tutte le risposte sono dict con `status`: "ok" | "not_found" | "forbidden".
"""
import logging
from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Optional

from nova_deluxe.mock import clienti_store as store

logger = logging.getLogger("nova_core_logger")

LIMITE_DEFAULT = 30
LIMITE_MAX = 100
_PRIORITA = {"A": 0, "M": 1, "B": 2}


class McpError(RuntimeError):
    """Errore di trasporto o di protocollo verso il server MCP (qui: tool sconosciuto)."""


def _codice_cliente_from_args(arguments: dict) -> str:
    if "codice_soggetto" in arguments:
        return str(int(arguments["codice_soggetto"]))
    return str(int(float(arguments["codice_cliente_num"])))


def _cliente_or_error(arguments: dict):
    res = store.get_cliente(_codice_cliente_from_args(arguments), arguments.get("cdagente"))
    return res.get("cliente"), (None if res["status"] == "ok" else res)


def _not_found(messaggio: str) -> dict:
    return {"status": "not_found", "messaggio": messaggio}


# ---- tool sul singolo cliente -----------------------------------------------------------

def _anagrafica(c: dict) -> dict:
    return {
        "status": "ok",
        "nome": f"{c['nome']} {c['cognome']}".upper(),
        "data_nascita": c["data_nascita"],
        "luogo_nascita": c.get("luogo_nascita"),
        "sesso": c.get("sesso"),
        "residenza": store.residenza(c),
        "comune": c["indirizzo"]["comune"],
        "professione": c.get("professione"),
        "profilo_idd": c.get("profilo_idd"),
        "orizzonte_temporale": (c.get("target_market") or {}).get("orizzonte_temporale"),
        "capacita_sostenere_perdite": (c.get("target_market") or {}).get("capacita_sostenere_perdite"),
        "fascia_reddito": c.get("fascia_reddito"),
        "fascia_patrimonio": c.get("fascia_patrimonio"),
        "preferenze_sostenibilita": (c.get("target_market") or {}).get("preferenze_esg"),
        "data_ultima_visita": c.get("ultima_visita"),
        "data_prossima_visita": c.get("prossima_visita"),
        "iban_pagamento_polizze": c.get("iban_pagamento"),
    }


def get_anagrafica_cliente(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    return err or _anagrafica(c)


def get_target_market(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    if err:
        return err
    if not c.get("target_market"):
        return _not_found("Nessun profilo di target market raccolto per il cliente.")
    return {"status": "ok", "data_profilo": c.get("data_ultimo_profilo"), "profilo_idd": c.get("profilo_idd"),
            **c["target_market"]}


def get_ultimo_profilo(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    if err:
        return err
    if not c.get("bisogni"):
        return _not_found("Nessun profilo di dialogo raccolto per il cliente.")
    return {"status": "ok", "data_profilo": c.get("data_ultimo_profilo"),
            "bisogni_per_area": c["bisogni"]["aree"], "obiettivi": c["bisogni"]["obiettivi"],
            "risorse_economiche": c["bisogni"]["risorse"],
            "nucleo_familiare": {"numero_componenti": 1 + len(c.get("famiglia", [])),
                                 "figli": sum(1 for f in c.get("famiglia", []) if f["relazione"] in ("Figlio", "Figlia"))}}


def _portafoglio(c: dict) -> dict:
    polizze = c.get("polizze", [])
    if not polizze:
        return _not_found("Il cliente non ha polizze in vigore o uscite.")
    in_vigore = [p for p in polizze if p["stato"] == "In vigore"]
    return {"status": "ok", "polizze": polizze,
            "totali": {"polizze_in_vigore": len(in_vigore),
                       "polizze_uscite": len(polizze) - len(in_vigore),
                       "premio_in_vigore": round(sum(p["premio_annuo"] or 0 for p in in_vigore), 2)}}


def get_portafoglio_cliente(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    return err or _portafoglio(c)


def _alert(c: dict) -> dict:
    a = c.get("alert") or {}
    if not (a.get("arretrati") or a.get("priorita_scadenza") or a.get("proroga") or a.get("salto_rata")
            or a.get("semaforo_rischio")):
        return _not_found("Nessuna criticità per il cliente.")
    return {"status": "ok", **a}


def get_alert_cliente(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    return err or _alert(c)


def _nbo(c: dict) -> dict:
    nbo = c.get("nbo") or {}
    if not nbo.get("prodotti_consigliati"):
        return _not_found("Nessun prodotto consigliato per il cliente.")
    return {"status": "ok", **nbo}


def get_nbo(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    return err or _nbo(c)


def _campagne_attive(c: dict) -> dict:
    oggi = store.oggi().isoformat()
    attive = [k for k in c.get("campagne", []) if k["periodo_da"] <= oggi <= k["periodo_a"]]
    if not attive:
        return _not_found("Nessuna campagna attiva sul cliente.")
    return {"status": "ok", "campagne": attive}


def get_campagne_attive(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    return err or _campagne_attive(c)


def get_brief_cliente(arguments: dict) -> dict:
    c, err = _cliente_or_error(arguments)
    if err:
        return err
    oggi = store.oggi().isoformat()
    passati = [a for a in c.get("appuntamenti", []) if a["data"] < oggi]
    futuri = [a for a in c.get("appuntamenti", []) if a["data"] >= oggi]
    return {
        "status": "ok",
        "anagrafica": _anagrafica(c),
        "target_market": get_target_market({"codice_soggetto": c["codice_cliente"]}),
        "portafoglio": _portafoglio(c),
        "alert": _alert(c),
        "nbo": _nbo(c),
        "campagne_attive": _campagne_attive(c),
        "appuntamenti_passati": passati[-5:][::-1] or "Nessun appuntamento passato",
        "appuntamenti_futuri": futuri or "Nessun appuntamento futuro programmato",
    }


# ---- agenda del consulente ------------------------------------------------------------

def _appuntamenti(cdagente, codice_cliente: Optional[str] = None) -> List[dict]:
    out = []
    for c in store.clienti_del_consulente(cdagente):
        if codice_cliente and c["codice_cliente"] != codice_cliente:
            continue
        for a in c.get("appuntamenti", []):
            out.append({**a, "codice_soggetto": int(c["codice_cliente"]), "cliente": store.nome_completo(c),
                        "comune_cliente": c["indirizzo"]["comune"]})
    return sorted(out, key=lambda a: (a["data"], a["ora_inizio"]))


def _filtro_date(apps: List[dict], da: date, a: date) -> List[dict]:
    return [x for x in apps if da.isoformat() <= x["data"] <= a.isoformat()]


def _codice_cliente_opt(arguments: dict) -> Optional[str]:
    return str(int(arguments["codice_soggetto"])) if arguments.get("codice_soggetto") is not None else None


def get_appuntamenti_settimana(arguments: dict) -> dict:
    rif = store.parse_iso(arguments.get("data_riferimento")) or store.oggi()
    lunedi = rif - timedelta(days=rif.weekday())
    domenica = lunedi + timedelta(days=6)
    apps = _filtro_date(_appuntamenti(arguments["cdagente"], _codice_cliente_opt(arguments)), lunedi, domenica)
    if not apps:
        return {"status": "not_found", "settimana_da": lunedi.isoformat(), "settimana_a": domenica.isoformat(),
                "messaggio": "Nessun appuntamento in agenda nella settimana."}
    return {"status": "ok", "settimana_da": lunedi.isoformat(), "settimana_a": domenica.isoformat(),
            "numero_appuntamenti": len(apps), "appuntamenti": apps}


def get_appuntamenti_passati(arguments: dict) -> dict:
    ieri = store.oggi() - timedelta(days=1)
    da = store.parse_iso(arguments.get("data_da")) or (ieri - timedelta(days=29))
    a = min(store.parse_iso(arguments.get("data_a")) or ieri, ieri)
    apps = _filtro_date(_appuntamenti(arguments["cdagente"], _codice_cliente_opt(arguments)), da, a)
    if not apps:
        return {"status": "not_found", "data_da": da.isoformat(), "data_a": a.isoformat(),
                "messaggio": "Nessun appuntamento passato nel periodo."}
    esiti: Dict[str, int] = {}
    for x in apps:
        esiti[x["esito"] or "Esito non registrato"] = esiti.get(x["esito"] or "Esito non registrato", 0) + 1
    return {"status": "ok", "data_da": da.isoformat(), "data_a": a.isoformat(),
            "numero_appuntamenti": len(apps), "conteggio_esiti": esiti, "appuntamenti": apps}


def get_appuntamenti_futuri(arguments: dict) -> dict:
    da = store.parse_iso(arguments.get("data_da")) or store.oggi()
    a = store.parse_iso(arguments.get("data_a")) or (store.oggi() + timedelta(days=90))
    apps = [x for x in _filtro_date(_appuntamenti(arguments["cdagente"], _codice_cliente_opt(arguments)), da, a)
            if x["stato"] == "Pianificato"]
    if not apps:
        return {"status": "not_found", "data_da": da.isoformat(), "data_a": a.isoformat(),
                "messaggio": "Nessun appuntamento futuro in agenda nel periodo."}
    return {"status": "ok", "data_da": da.isoformat(), "data_a": a.isoformat(),
            "numero_appuntamenti": len(apps), "appuntamenti": apps}


# ---- portafoglio del consulente ---------------------------------------------------------

def _riga_portafoglio(c: dict) -> dict:
    oggi = store.oggi().isoformat()
    passati = [a for a in c.get("appuntamenti", []) if a["data"] < oggi]
    futuri = [a for a in c.get("appuntamenti", []) if a["data"] >= oggi and a["stato"] == "Pianificato"]
    return {
        "codice_soggetto": int(c["codice_cliente"]),
        "nome": c["nome"], "cognome": c["cognome"], "data_nascita": c["data_nascita"],
        "indirizzo": c["indirizzo"]["via"], "comune": c["indirizzo"]["comune"],
        "data_ultima_visita": c.get("ultima_visita"),
        "data_ultimo_profilo": c.get("data_ultimo_profilo"),
        "ultimo_appuntamento": passati[-1]["data"] if passati else None,
        "prossimo_appuntamento": futuri[0]["data"] if futuri else None,
        "priorita_scadenza": (c.get("alert") or {}).get("priorita_scadenza"),
        "prodotti_consigliati": (c.get("nbo") or {}).get("prodotti_consigliati", []),
        "campagne_attive": [{"nome": k["nome"], "stato": k["stato"]}
                            for k in c.get("campagne", []) if k["periodo_da"] <= oggi <= k["periodo_a"]],
    }


def cerca_clienti_portafoglio(arguments: dict) -> dict:
    righe = [_riga_portafoglio(c) for c in store.clienti_del_consulente(arguments["cdagente"])]
    via_map = {r["codice_soggetto"]: r["indirizzo"] for r in righe}

    if arguments.get("mesi_senza_visita") is not None:
        soglia = store.mesi_fa(int(arguments["mesi_senza_visita"])).isoformat()
        righe = [r for r in righe if not r["data_ultima_visita"] or r["data_ultima_visita"] < soglia]
    if arguments.get("mesi_senza_profilo") is not None:
        soglia = store.mesi_fa(int(arguments["mesi_senza_profilo"])).isoformat()
        righe = [r for r in righe if not r["data_ultimo_profilo"] or r["data_ultimo_profilo"] < soglia]
    if arguments.get("comune"):
        comune = store.normalizza(arguments["comune"])
        righe = [r for r in righe if store.normalizza(r["comune"]) == comune]
    if arguments.get("via"):
        via = store.normalizza(arguments["via"])
        righe = [r for r in righe if via in store.normalizza(via_map[r["codice_soggetto"]])]
    if arguments.get("campagna"):
        camp = store.normalizza(arguments["campagna"])
        righe = [r for r in righe if any(camp in store.normalizza(k["nome"]) for k in r["campagne_attive"])]
    if arguments.get("solo_in_campagna"):
        righe = [r for r in righe if r["campagne_attive"]]
    if arguments.get("priorita_scadenza"):
        righe = [r for r in righe if r["priorita_scadenza"] == str(arguments["priorita_scadenza"]).upper()]
    if arguments.get("solo_con_nbo"):
        righe = [r for r in righe if r["prodotti_consigliati"]]

    ordina = arguments.get("ordina_per") or "ultima_visita"
    if ordina == "priorita":
        righe.sort(key=lambda r: _PRIORITA.get(r["priorita_scadenza"], 9))
    elif ordina == "nome":
        righe.sort(key=lambda r: (r["cognome"], r["nome"]))
    else:  # visitati meno di recente per primi, mai visitati in testa
        righe.sort(key=lambda r: r["data_ultima_visita"] or "")

    if not righe:
        return _not_found("Nessun cliente del portafoglio rispetta i filtri indicati.")
    limite = min(int(arguments.get("limite") or LIMITE_DEFAULT), LIMITE_MAX)
    return {"status": "ok", "numero_clienti_trovati": len(righe), "troncato": len(righe) > limite,
            "clienti": righe[:limite]}


def get_campagne_portafoglio(arguments: dict) -> dict:
    oggi = store.oggi().isoformat()
    campagne: Dict[str, dict] = {}
    for c in store.clienti_del_consulente(arguments["cdagente"]):
        for k in c.get("campagne", []):
            if not (k["periodo_da"] <= oggi <= k["periodo_a"]):
                continue
            entry = campagne.setdefault(k["nome"], {"nome": k["nome"], "offerta": k["offerta"], "canale": k["canale"],
                                                    "periodo_da": k["periodo_da"], "periodo_a": k["periodo_a"],
                                                    "numero_clienti": 0, "clienti_per_stato": {}})
            entry["numero_clienti"] += 1
            entry["clienti_per_stato"][k["stato"]] = entry["clienti_per_stato"].get(k["stato"], 0) + 1
    if not campagne:
        return _not_found("Nessuna campagna attiva nel portafoglio.")
    return {"status": "ok", "numero_campagne": len(campagne), "campagne": list(campagne.values())}


def cerca_cliente(arguments: dict) -> dict:
    return store.cerca_cliente(arguments["nome"], arguments["cognome"], arguments["cdagente"])


_TOOLS: Dict[str, Callable[[dict], dict]] = {
    "cerca_cliente": cerca_cliente,
    "get_target_market": get_target_market,
    "get_ultimo_profilo": get_ultimo_profilo,
    "get_anagrafica_cliente": get_anagrafica_cliente,
    "get_brief_cliente": get_brief_cliente,
    "get_portafoglio_cliente": get_portafoglio_cliente,
    "get_alert_cliente": get_alert_cliente,
    "get_nbo": get_nbo,
    "get_campagne_attive": get_campagne_attive,
    "get_appuntamenti_settimana": get_appuntamenti_settimana,
    "get_appuntamenti_passati": get_appuntamenti_passati,
    "get_appuntamenti_futuri": get_appuntamenti_futuri,
    "cerca_clienti_portafoglio": cerca_clienti_portafoglio,
    "get_campagne_portafoglio": get_campagne_portafoglio,
}


class McpClienteInsightClient:
    """Interfaccia: `call_tool(nome, arguments) -> dict`."""

    def __init__(self, settings: Any = None):
        self.settings = settings

    def call_tool(self, name: str, arguments: Optional[dict] = None) -> dict:
        if name not in _TOOLS:
            raise McpError(f"Tool MCP sconosciuto: {name}")
        logger.debug(f"[mock MCP] {name}({arguments})")
        return _TOOLS[name](dict(arguments or {}))
