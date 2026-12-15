"""Blocco B · validazione dei modelli -> output/validazione.txt

- adesione: AUC in validazione incrociata (5 fold x 3 ripetizioni) della logistica scelta,
  confrontata con random forest e gradient boosting; validazione temporale (stima fino a
  febbraio 2026, prova da marzo 2026); calibrazione per quintili.
- premio: quota di varianza del log-premio spiegata dal solo prodotto e da altre variabili.
- abbandono: AUC in validazione incrociata raggruppata per cliente.

Uso:  python validazione.py
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict

import modelli as M
from comune import OUTPUT, carica

warnings.filterwarnings("ignore")


def auc_cv(modello, X, y, ripetizioni=3):
    return np.mean([roc_auc_score(y, cross_val_predict(modello, X, y, method="predict_proba",
                    cv=StratifiedKFold(5, shuffle=True, random_state=s))[:, 1]) for s in range(ripetizioni)])


def main():
    d = carica()
    righe = []
    scrivi = righe.append

    # ---- 1. adesione
    X, y, o = M.dati_adesione(d)
    logit = LogisticRegression(max_iter=5000)
    scrivi("MODELLO 1 · ADESIONE (1.800 offerte, adesione media %.3f)" % y.mean())
    base = [c for c in X if c.startswith("prod_")] + ["canale_banca"]
    scrivi("  AUC validazione incrociata:")
    scrivi("    solo prodotto e canale            %.3f" % auc_cv(logit, X[base], y))
    scrivi("    logistica scelta (tutte le var.)  %.3f" % auc_cv(logit, X, y))
    scrivi("    random forest                     %.3f" % auc_cv(RandomForestClassifier(
        500, min_samples_leaf=15, max_features=0.3, random_state=0, n_jobs=-1), X, y))
    scrivi("    gradient boosting                 %.3f" % auc_cv(HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.03, max_iter=300, l2_regularization=1.0), X, y))
    tr = (o.data_proposta < "2026-03-01").to_numpy()
    fit = M.stima_adesione(X[tr], y[tr])
    p_te = M.prevedi_adesione(fit, X[~tr])
    scrivi("  Validazione temporale (stima fino a feb 2026, prova su %d offerte da mar 2026): AUC %.3f"
           % ((~tr).sum(), roc_auc_score(y[~tr], p_te)))
    rf = RandomForestClassifier(500, min_samples_leaf=15, max_features=0.3, random_state=0, n_jobs=-1)
    rf.fit(X[tr], y[tr])
    scrivi("  Validazione temporale random forest: AUC %.3f" % roc_auc_score(y[~tr], rf.predict_proba(X[~tr])[:, 1]))
    p_cv = cross_val_predict(logit, X, y, method="predict_proba",
                             cv=StratifiedKFold(5, shuffle=True, random_state=1))[:, 1]
    q = pd.qcut(p_cv, 5, labels=False)
    cal = pd.DataFrame({"prevista": p_cv, "reale": y}).groupby(q).mean().round(3)
    scrivi("  Calibrazione per quintili di probabilita' prevista (prevista / reale):")
    for i, r in cal.iterrows():
        scrivi("    Q%d  %.3f / %.3f" % (i + 1, r.prevista, r.reale))

    # ---- 2. premio
    o2 = d["offerte"][d["offerte"].polizza_emessa_id.notna()]
    pol = d["portafoglio"].drop_duplicates("polizza_id")[["polizza_id", "premio_riferimento_eur"]]
    e = o2.merge(pol, left_on="polizza_emessa_id", right_on="polizza_id").merge(d["clienti"], on="cliente_id")
    e["log_premio"] = np.log(e.premio_riferimento_eur)
    e["budget"] = e.budget_mensile_fascia_eur.fillna("NA")
    e["rischio"] = e.propensione_rischio.fillna("NA")
    r1 = smf.ols("log_premio ~ C(prodotto_id)", e).fit()
    r2 = smf.ols("log_premio ~ C(prodotto_id) + eta_al_2026_11_30 + C(budget) + C(rischio) + C(canale)", e).fit()
    scrivi("")
    scrivi("MODELLO 2 · PREMIO (%d polizze nate da offerte accettate)" % len(e))
    scrivi("  R2 aggiustato log-premio: solo prodotto %.3f; + eta', budget, rischio, canale %.3f"
           % (r1.rsquared_adj, r2.rsquared_adj))

    # ---- 3. abbandono
    pf = M.dati_abbandono(d)
    Xa = M.matrice_abbandono(pf)
    ya = pf.chiude.to_numpy()
    pa = cross_val_predict(LogisticRegression(max_iter=5000), Xa, ya, method="predict_proba",
                           cv=GroupKFold(5), groups=pf.cliente_id)[:, 1]
    scrivi("")
    scrivi("MODELLO 3 · ABBANDONO (%d polizza-mesi, %d chiusure)" % (len(ya), ya.sum()))
    scrivi("  tasso annuo medio di chiusura %.3f" % (1 - (1 - ya.mean()) ** 12))
    scrivi("  AUC validazione incrociata per cliente %.3f" % roc_auc_score(ya, pa))

    testo = "\n".join(righe)
    (OUTPUT / "validazione.txt").write_text(testo + "\n", encoding="utf-8")
    print(testo)


if __name__ == "__main__":
    main()
