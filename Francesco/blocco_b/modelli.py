"""Blocco B · i tre modelli statistici.

1. adesione: regressione logistica sulle 1.800 offerte storiche (adesione entro 30 giorni);
2. premio:   premio medio per prodotto delle polizze nate da offerte accettate;
3. abbandono: regressione logistica mensile sulla chiusura delle polizze (riscatti totali e disdette).
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from comune import variabili_adesione


# ---------- 1. Adesione ----------
def dati_adesione(d):
    o = d["offerte"].copy()
    o["t0"] = o.data_proposta
    X = variabili_adesione(o, d, prima_del_contatto=False)
    return X, o.adesione_30g.to_numpy(), o


def stima_adesione(X, y):
    return sm.Logit(y, sm.add_constant(X, has_constant="add")).fit(disp=0)


def prevedi_adesione(fit, X):
    return np.asarray(fit.predict(sm.add_constant(X, has_constant="add")))


# ---------- 2. Premio ----------
def dati_premio(d):
    o, pf = d["offerte"], d["portafoglio"]
    pol = pf.drop_duplicates("polizza_id")[["polizza_id", "premio_riferimento_eur"]]
    em = o[o.polizza_emessa_id.notna()].merge(pol, left_on="polizza_emessa_id", right_on="polizza_id")
    return em[["prodotto_id", "premio_riferimento_eur"]]


def stima_premio(em):
    """Premio atteso per prodotto: la media. Nei dati altre variabili non aggiungono nulla."""
    return em.groupby("prodotto_id").premio_riferimento_eur.mean()


# ---------- 3. Abbandono ----------
def dati_abbandono(d):
    pf = d["portafoglio"].copy()
    pf["chiude"] = (pf.attiva_fine_mese == 0).astype(int)
    # polizze e valore del cliente all'inizio del mese (prima di un'eventuale chiusura)
    pf["n_pol_cliente"] = pf.groupby(["cliente_id", "mese"]).polizza_id.transform("nunique")
    pf["log_valore_cliente"] = np.log1p(pf.groupby(["cliente_id", "mese"]).valore_inizio_eur.transform("sum"))
    pf["mesi_vita"] = (pf.m - pf.data_inizio).dt.days / 30.44
    return pf


def matrice_abbandono(pf):
    X = pd.DataFrame(index=pf.index)
    for p in ["FS", "PS", "RC", "SP"]:
        X[f"prod_{p}"] = (pf.prodotto_id == p).astype(float)
    X["canale_banca"] = (pf.canale == "BANCA").astype(float)
    X["portafoglio_iniziale"] = (pf.origine == "PORTAFOGLIO_INIZIALE").astype(float)
    X["mesi_vita"] = pf.mesi_vita
    X["n_pol_cliente"] = pf.n_pol_cliente
    X["log_valore_cliente"] = pf.log_valore_cliente
    return X


def stima_abbandono(pf):
    X = matrice_abbandono(pf)
    return sm.Logit(pf.chiude.to_numpy(), sm.add_constant(X, has_constant="add")).fit(disp=0)


def rischio_annuo(fit, pf_righe):
    p_mese = np.asarray(fit.predict(sm.add_constant(matrice_abbandono(pf_righe), has_constant="add")))
    return 1 - (1 - p_mese) ** 12
