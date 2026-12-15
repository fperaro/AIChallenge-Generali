"""
"Server" mock dei dati cliente.

Lettura da `mock/data/clienti/clients.json`. Le risposte
seguono lo stesso formato di un server MCP: dict con `status` = "ok" | "not_found" |
"forbidden" (+ `messaggio`).

Le date del file (visite, appuntamenti, campagne, note) sono riferite a
`_reference_date` e vengono traslate di un multiplo di 7 giorni verso la data di
oggi, così agenda e filtri "non visitati da N mesi" restano sensati (e i giorni della
settimana restano gli stessi) anche eseguendo il codice mesi dopo.
"""
import copy
import difflib
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Dict, List, Optional

from nova_deluxe.mock.loader import load_json

_DATE_FIELDS_CLIENTE = ("ultima_visita", "prossima_visita", "data_ultimo_profilo")


def _today() -> date:
    return date.today()


@lru_cache
def _shift_days() -> int:
    ref = date.fromisoformat(load_json("clienti/clients.json")["_reference_date"])
    return ((_today() - ref).days // 7) * 7


def shift_date(value: Optional[str]) -> Optional[str]:
    """Trasla una data ISO (YYYY-MM-DD) del file mock verso oggi."""
    if not value:
        return value
    return (date.fromisoformat(value) + timedelta(days=_shift_days())).isoformat()


@lru_cache
def _clienti() -> List[dict]:
    clienti = copy.deepcopy(load_json("clienti/clients.json")["clienti"])
    for c in clienti:
        for f in _DATE_FIELDS_CLIENTE:
            c[f] = shift_date(c.get(f))
        for a in c.get("appuntamenti", []):
            a["data"] = shift_date(a["data"])
        for camp in c.get("campagne", []):
            camp["periodo_da"] = shift_date(camp["periodo_da"])
            camp["periodo_a"] = shift_date(camp["periodo_a"])
        for n in c.get("note", []):
            n["data"] = shift_date(n["data"])
    return clienti


# ---- Note: store in memoria --------------------------------------------------------
_NOTE_STORE: Dict[str, List[dict]] = {}


def _note_store() -> Dict[str, List[dict]]:
    if not _NOTE_STORE:
        for c in _clienti():
            _NOTE_STORE[c["codice_cliente"]] = [dict(n) for n in c.get("note", [])]
    return _NOTE_STORE


def reset_note_store():
    """Ripristina le note del file mock (es. tra un test e l'altro)."""
    _NOTE_STORE.clear()


# ---- Accesso ai clienti --------------------------------------------------------------

def normalizza(testo: Optional[str]) -> str:
    return " ".join((testo or "").strip().upper().split())


def nome_completo(c: dict) -> str:
    return f"{c['nome']} {c['cognome']}"


def residenza(c: dict) -> str:
    i = c["indirizzo"]
    return f"{i['via']}, {i['cap']}, {i['comune']}, {i['provincia']}".upper()


def clienti_del_consulente(cdagente) -> List[dict]:
    return [c for c in _clienti() if str(c["cdagente"]) == str(cdagente)]


def trova_per_codice_cliente(codice_cliente) -> Optional[dict]:
    return next((c for c in _clienti() if c["codice_cliente"] == str(codice_cliente)), None)


def get_cliente(codice_cliente, cdagente=None) -> dict:
    """{"status": "ok", "cliente": {...}} oppure not_found / forbidden come il server MCP."""
    c = trova_per_codice_cliente(codice_cliente)
    if c is None:
        return {"status": "not_found", "messaggio": f"Nessun cliente trovato con codice {codice_cliente}."}
    if cdagente is not None and str(c["cdagente"]) != str(cdagente):
        return {"status": "forbidden",
                "messaggio": "Il cliente non risulta associato al tuo portafoglio: non posso mostrarne i dati."}
    return {"status": "ok", "cliente": c}


def cerca_cliente(nome: str, cognome: str, cdagente) -> dict:
    """Ricerca per nome e cognome nel perimetro del consulente.

    Risposta come il tool MCP `cerca_cliente`:
    - status ok + clienti (uno o piu' omonimi)
    - status suggerimenti + suggerimenti (nomi simili, es. errori di battitura/dettatura)
    - status not_found
    """
    mine = clienti_del_consulente(cdagente)
    target = normalizza(f"{nome} {cognome}")
    trovati = [c for c in mine if normalizza(nome_completo(c)) == target]
    if trovati:
        return {"status": "ok", "clienti": [
            {"codice_soggetto": int(c["codice_cliente"]), "nome": c["nome"].upper(), "cognome": c["cognome"].upper(),
             "data_nascita": c["data_nascita"]} for c in trovati]}

    nomi = {normalizza(nome_completo(c)): c for c in mine}
    simili = difflib.get_close_matches(target, list(nomi), n=3, cutoff=0.8)
    if simili:
        return {"status": "suggerimenti", "suggerimenti": [
            {"nome": nomi[s]["nome"].upper(), "cognome": nomi[s]["cognome"].upper(),
             "data_nascita": nomi[s]["data_nascita"]} for s in simili]}
    return {"status": "not_found", "messaggio": f"Nessun cliente {nome} {cognome} nel portafoglio."}


# ---- Note ----------------------------------------------------------------------------

def leggi_note(codice_cliente) -> dict:
    if trova_per_codice_cliente(codice_cliente) is None:
        return {"numeroNote": 0, "note": [], "errore": "cliente non trovato"}
    note = sorted(_note_store().get(str(codice_cliente), []), key=lambda n: n["data"], reverse=True)
    return {"numeroNote": len(note),
            "note": [{"dataInserimento": n["data"], "testo": n["testo"]} for n in note]}


def inserisci_nota(codice_cliente, testo: str) -> dict:
    if trova_per_codice_cliente(codice_cliente) is None:
        return {"esito": "KO", "messaggio": "Cliente non trovato: nota non inserita."}
    _note_store().setdefault(str(codice_cliente), []).append({"data": _today().isoformat(), "testo": testo})
    return {"esito": "OK", "messaggio": "Nota inserita correttamente."}


# ---- Utility date --------------------------------------------------------------------

def parse_iso(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


def mesi_fa(n: int) -> date:
    oggi = _today()
    anno, mese = oggi.year, oggi.month - n
    while mese <= 0:
        mese += 12
        anno -= 1
    giorno = min(oggi.day, 28)
    return date(anno, mese, giorno)


def oggi() -> date:
    return _today()
