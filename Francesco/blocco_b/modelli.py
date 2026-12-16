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


def stima_adesione(X, y, pesi=None):
    """Logistica; con `pesi` (correzione del bias di selezione) e' una logistica pesata."""
    Xc = sm.add_constant(X, has_constant="add")
    if pesi is None:
        return sm.Logit(y, Xc).fit(disp=0)
    return sm.GLM(y, Xc, family=sm.families.Binomial(), var_weights=pesi).fit()


# ---------- 1b. Correzione del bias di selezione ----------
def _variabili_selezione(df, data):
    """Caratteristiche del cliente che potrebbero guidare la scelta della rete."""
    X = pd.DataFrame(index=df.index)
    eta = (data - df.data_nascita).dt.days / 3652.5          # in decenni
    X["eta"], X["eta2"] = eta, eta ** 2
    X["profilo_assente"] = df.profilo_aggiornato_il.isna().astype(float)
    X["consenso"] = df.consenso_marketing.astype(float)
    X["remoto"] = (df.canale_preferito == "REMOTO").astype(float)
    X["anni_relazione"] = (data - df.cliente_dal).dt.days / 3652.5
    for c in ["A02", "A03", "A04", "A05", "A06"]:
        X[f"consulente_{c}"] = (df.consulente_id == c).astype(float)
    for b in ["INVESTIMENTO", "RISPARMIO", "PREVIDENZA", "SALUTE", "CASA"]:
        X[f"bisogno_{b}"] = (df.bisogno_prioritario == b).astype(float)
    return sm.add_constant(X, has_constant="add")


def pesi_selezione(d):
    """Pesi di probabilita' inversa (stabilizzati e troncati all'1-99%) per ogni offerta storica.

    La rete sceglie (a) a quali clienti fare un'offerta in un mese e (b) quale prodotto proporre.
    (a) logistica sul pannello cliente-mese dei clienti attivi; (b) logit multinomiale del prodotto
    tra le offerte fatte. Peso = P(marginale) / P(stimata dal modello), per ciascuna delle due scelte.
    """
    cl, pf, o = d["clienti"], d["portafoglio"], d["offerte"].copy()
    o["m"] = o.data_proposta.dt.to_period("M").dt.to_timestamp()

    # (a) chi riceve un'offerta nel mese: clienti con polizze attive a fine mese precedente
    att = pf.loc[pf.attiva_fine_mese == 1, ["cliente_id", "m"]].drop_duplicates()
    att["m"] = att.m + pd.offsets.MonthBegin(1)
    att = att[(att.m >= o.m.min()) & (att.m <= o.m.max())]
    n_off = o.groupby(["cliente_id", "m"]).size().rename("n_off")
    pan = att.join(n_off, on=["cliente_id", "m"]).fillna({"n_off": 0}).merge(cl, on="cliente_id")
    y_sel = (pan.n_off > 0).astype(int).to_numpy()
    fit_a = sm.Logit(y_sel, _variabili_selezione(pan, pan.m)).fit(disp=0)
    pan["p"] = np.asarray(fit_a.predict(_variabili_selezione(pan, pan.m)))
    p_a = o[["cliente_id", "m"]].merge(pan[["cliente_id", "m", "p"]], on=["cliente_id", "m"], how="left").p
    p_a = p_a.fillna(y_sel.mean()).to_numpy()          # offerte a clienti senza polizze attive
    w_a = y_sel.mean() / p_a

    # (b) quale prodotto viene proposto
    oc = o.merge(cl, on="cliente_id", how="left")
    codici = pd.Categorical(oc.prodotto_id).codes
    Xb = _variabili_selezione(oc, oc.data_proposta)
    fit_b = sm.MNLogit(codici, Xb).fit(disp=0, maxiter=300)
    p_b = np.asarray(fit_b.predict(Xb))[np.arange(len(oc)), codici]
    w_b = pd.Series(codici).map(pd.Series(codici).value_counts(normalize=True)).to_numpy() / p_b

    w = w_a * w_b
    w = np.clip(w, *np.quantile(w, [0.01, 0.99]))
    diagnostica = {"auc_chi_riceve": _auc(y_sel, pan.p.to_numpy()),
                   "p_value_prodotto": float(fit_b.llr_pvalue),
                   "campione_efficace": float(w.sum() ** 2 / (w ** 2).sum())}
    return w / w.mean(), diagnostica


def _auc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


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
