"""Blocco B · funzioni comuni: percorsi, caricamento dei dati, ipotesi e variabili.

Tutte le ipotesi non stimabili dai dati stanno in IPOTESI: si cambiano solo qui.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RADICE = Path(__file__).resolve().parents[2]
# i dati stanno in organizzazione/materiali nel repository, in materiali/ nella copia sul Desktop
_KIT = Path("materiali") / "Vita_Sicura_Kit_studenti" / "dati"
DATI = next((p for p in (RADICE / "organizzazione" / _KIT, RADICE / _KIT) if p.exists()),
            RADICE / "organizzazione" / _KIT)
OUTPUT = Path(__file__).resolve().parent / "output"

DATA_RIFERIMENTO = pd.Timestamp("2026-11-30")   # fine dello storico
INIZIO_PIANO = pd.Timestamp("2027-01-11")       # primo giorno delle NBA

# Ipotesi dichiarate (non stimabili dai dati). Vedi DECISIONI.md.
IPOTESI = {
    # quota di rischio di abbandono evitata da un colloquio
    "riduzione_abbandono_colloquio": 0.15,
    # anni di margine persi quando una polizza si chiude
    "anni_margine_persi": 3,
    # orizzonte (anni) su cui conta l'informazione raccolta da RIPROFILARE/APPROFONDIRE
    "anni_valore_informazione": 1,
    # probabilita' di recuperare il consenso marketing in un colloquio (clienti con consenso 0)
    "p_recupero_consenso": 0.30,
    # numero di ricampionamenti bootstrap per il valore prudente
    "n_bootstrap": 200,
    # quantile del bootstrap usato come valore prudente
    "quantile_prudente": 0.10,
}

# Bisogno dichiarato -> prodotto che lo soddisfa (ASSISTENZA non ha un prodotto)
BISOGNO_PRODOTTO = {"INVESTIMENTO": "FS", "RISPARMIO": "RC", "PREVIDENZA": "PS",
                    "SALUTE": "SP", "CASA": "CS"}
PRODOTTI = ["CS", "FS", "PS", "RC", "SP"]


def carica():
    """Legge i CSV del kit e restituisce un dizionario di DataFrame."""
    d = {
        "clienti": pd.read_csv(DATI / "profilazione_clienti.csv",
                               parse_dates=["data_nascita", "cliente_dal", "profilo_aggiornato_il"]),
        "portafoglio": pd.read_csv(DATI / "portafoglio_mensile.csv", parse_dates=["data_inizio"]),
        "offerte": pd.read_csv(DATI / "offerte.csv", parse_dates=["data_proposta", "esito_disponibile_il"]),
        "prodotti": pd.read_csv(DATI / "prodotti.csv"),
        "nba": pd.read_csv(DATI / "nba.csv"),
    }
    d["portafoglio"]["m"] = pd.to_datetime(d["portafoglio"]["mese"])
    return d


def _sinistri_6_mesi(portafoglio, chiavi):
    """Numero di sinistri del cliente nei 6 mesi prima della data t0 di ogni riga di `chiavi`."""
    ev = portafoglio.loc[portafoglio.causale_liquidazione.eq("SINISTRO"), ["cliente_id", "m"]]
    j = chiavi[["rid", "cliente_id", "t0"]].merge(ev, on="cliente_id")
    t0 = j.t0.clip(upper=DATA_RIFERIMENTO + pd.Timedelta(days=1))   # lo storico finisce a novembre 2026
    j = j[(j.m < t0) & (j.m >= t0 - pd.DateOffset(months=6))]
    return j.groupby("rid").size().reindex(chiavi.rid, fill_value=0).to_numpy()


def variabili_adesione(righe, d, prima_del_contatto):
    """Costruisce le variabili del modello di adesione.

    righe: DataFrame con cliente_id, prodotto_id, t0 (data della proposta) e, per le offerte
           storiche, bisogno_dichiarato, orizzonte_dichiarato_anni, canale.
    prima_del_contatto: True per le NBA future, dove bisogno e orizzonte dichiarati non esistono
           ancora (si usa lo stato «non dichiarato», presente anche nello storico).
    """
    cl, pf, pr = d["clienti"], d["portafoglio"], d["prodotti"].set_index("prodotto_id")
    r = righe.reset_index(drop=True).copy()
    r["rid"] = np.arange(len(r))
    r = r.merge(cl[["cliente_id", "data_nascita", "bisogno_prioritario", "canale_preferito"]],
                on="cliente_id", how="left")
    bisogno_prod = r.prodotto_id.map(pr["bisogno"])
    eta = (r.t0 - r.data_nascita).dt.days / 365.25

    # polizze attive nel mese precedente la proposta
    # (per le NBA del 2027 si usa l'ultimo mese dello storico, novembre 2026)
    mese_prec = (r.t0.dt.to_period("M") - 1).dt.to_timestamp().clip(
        upper=DATA_RIFERIMENTO.to_period("M").to_timestamp())
    att = pf[pf.attiva_fine_mese == 1].groupby(["cliente_id", "m"]).polizza_id.nunique()
    n_pol = pd.Series([att.get((c, m), 0) for c, m in zip(r.cliente_id, mese_prec)])

    if prima_del_contatto:
        r["bisogno_dichiarato"] = np.nan
        r["orizzonte_dichiarato_anni"] = np.nan
    oriz_min = r.prodotto_id.map(pr["orizzonte_min_anni"])

    X = pd.DataFrame(index=r.index)
    for p in PRODOTTI[1:]:                       # CS e' la categoria di riferimento
        X[f"prod_{p}"] = (r.prodotto_id == p).astype(float)
    X["canale_banca"] = (r.canale == "BANCA").astype(float)
    X["canale_coerente"] = ((r.canale_preferito == "PRESENZA") == (r.canale == "AGENZIA")).astype(float)
    X["bisogno_dich_coerente"] = (r.bisogno_dichiarato == bisogno_prod).astype(float)
    X["bisogno_dich_assente"] = r.bisogno_dichiarato.isna().astype(float)
    X["bisogno_profilo_coerente"] = (r.bisogno_prioritario == bisogno_prod).astype(float)
    X["orizzonte_scarto"] = (r.orizzonte_dichiarato_anni - oriz_min).fillna(0).clip(-10, 20)
    X["orizzonte_assente"] = r.orizzonte_dichiarato_anni.isna().astype(float)
    X["senza_polizze_attive"] = (n_pol == 0).astype(float)
    X["sinistro_6_mesi"] = (_sinistri_6_mesi(pf, r) > 0).astype(float)
    X["salute_over60"] = ((r.prodotto_id == "SP") & (eta > 60)).astype(float)
    X["gennaio_febbraio"] = r.t0.dt.month.isin([1, 2]).astype(float)
    return X


def canale_cliente(d):
    """Canale distributivo (AGENZIA/BANCA) della polizza piu' recente del cliente."""
    pf = d["portafoglio"]
    ult = pf.sort_values("data_inizio").drop_duplicates("cliente_id", keep="last")
    return ult.set_index("cliente_id").canale
