"""Blocco B · confronto dei modelli sul VALORE, non solo sull'AUC -> output/confronto_modelli.txt

Domanda: se la rete avesse fatto solo le offerte storiche che un modello giudica migliori,
quanta parte del contributo economico effettivamente raccolto avrebbe ottenuto?
Contributo realizzato di un'offerta = premio della polizza emessa x coefficiente (0 se rifiutata).

Confronta:
- caso (scelta casuale);
- solo prodotto: tasso medio di adesione del prodotto x contributo medio (simile a usare la
  produzione attesa del kit, che dipende solo dal prodotto);
- logistica senza e con correzione del bias di selezione (pesi di modelli.pesi_selezione);
- logistica con interazioni prodotto x caratteristiche, con diverse penalita' (prior gaussiana).
Prova anche prior gaussiane di forza crescente sul modello di abbandono.

Uso:  python confronto_modelli.py   (~1 minuto)
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import modelli as M
from comune import OUTPUT, carica

warnings.filterwarnings("ignore")
RIPETIZIONI = 5


def con_interazioni(X, eta):
    Z = X.copy()
    prodotti = [c for c in X if c.startswith("prod_")]
    Z["eta_35_50"] = ((eta > 35) & (eta <= 50)).astype(float).to_numpy()
    for p in prodotti:
        for v in ["bisogno_dich_coerente", "bisogno_profilo_coerente", "orizzonte_scarto",
                  "canale_banca", "sinistro_6_mesi", "eta_35_50"]:
            Z[f"{p}:{v}"] = Z[p] * Z[v]
    return Z


def previsioni_fuori_campione(crea, X, y, pesi=None):
    """Probabilita' previste in validazione incrociata, una serie per ripetizione."""
    serie = []
    for s in range(RIPETIZIONI):
        p = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=s).split(X, y):
            m = crea().fit(X.iloc[tr], y[tr], sample_weight=None if pesi is None else pesi[tr])
            p[te] = m.predict_proba(X.iloc[te])[:, 1]
        serie.append(p)
    return serie


def quota_catturata(punteggio, realizzato, quota):
    k = int(len(punteggio) * quota)
    return realizzato[np.argsort(-punteggio)[:k]].sum() / realizzato.sum()


def main():
    d = carica()
    X, y, o = M.dati_adesione(d)
    pr = d["prodotti"].set_index("prodotto_id")
    premio_pol = d["portafoglio"].drop_duplicates("polizza_id").set_index("polizza_id").premio_riferimento_eur
    coeff = o.prodotto_id.map(pr.coeff_contributo_primo_anno).to_numpy()
    realizzato = o.polizza_emessa_id.map(premio_pol).fillna(0).to_numpy() * coeff
    contributo_medio = o.prodotto_id.map(M.stima_premio(M.dati_premio(d))).to_numpy() * coeff
    tasso_prodotto = pd.Series(y).groupby(o.prodotto_id.values).transform("mean").to_numpy()
    eta = (o.data_proposta - o.cliente_id.map(d["clienti"].set_index("cliente_id").data_nascita)).dt.days / 365.25
    Xi = con_interazioni(X, eta)

    r = []
    r.append("CONFRONTO SUL VALORE · 1.800 offerte, contributo realizzato totale %.0f EUR" % realizzato.sum())
    r.append("Quota del contributo raccolto facendo solo il 25% / 50% di offerte migliori secondo il modello")
    r.append("(validazione incrociata 5 fold x %d ripetizioni)" % RIPETIZIONI)
    r.append("  %-34s AUC   top25%%  top50%%" % "")
    r.append("  %-34s  -    0.250   0.500" % "caso")
    s = tasso_prodotto * contributo_medio
    r.append("  %-34s  -    %.3f   %.3f" % ("solo prodotto", quota_catturata(s, realizzato, .25),
                                            quota_catturata(s, realizzato, .5)))
    pesi, _ = M.pesi_selezione(d)
    candidati = [("logistica senza correzione", lambda: LogisticRegression(max_iter=5000, C=1e4), X, None),
                 ("logistica con correzione (scelta)", lambda: LogisticRegression(max_iter=5000, C=1e4), X, pesi)]
    candidati += [(f"con interazioni, prior C={c}", (lambda c=c: LogisticRegression(max_iter=5000, C=c)), Xi, None)
                  for c in (0.03, 0.1, 0.3, 1.0)]
    oof_scelta = None
    for nome, crea, XX, w in candidati:
        P = previsioni_fuori_campione(crea, XX, y, w)
        if w is not None:
            oof_scelta = P
        auc = np.mean([roc_auc_score(y, p) for p in P])
        q25 = np.mean([quota_catturata(p * contributo_medio, realizzato, .25) for p in P])
        q50 = np.mean([quota_catturata(p * contributo_medio, realizzato, .5) for p in P])
        r.append("  %-34s %.3f  %.3f   %.3f" % (nome, auc, q25, q50))

    tr = (o.data_proposta < "2026-03-01").to_numpy()
    r.append("")
    r.append("Validazione temporale (stima fino a feb 2026, prova su %d offerte successive), top 50%%:" % (~tr).sum())
    s = tasso_prodotto[~tr] * contributo_medio[~tr]
    r.append("  solo prodotto                       %.3f" % quota_catturata(s, realizzato[~tr], .5))
    for nome, m, XX, w in [("logistica senza correzione", LogisticRegression(max_iter=5000, C=1e4), X, None),
                           ("logistica con correzione (scelta)", LogisticRegression(max_iter=5000, C=1e4), X, pesi),
                           ("con interazioni, prior C=0.3", LogisticRegression(max_iter=5000, C=0.3), Xi, None)]:
        p = m.fit(XX[tr], y[tr], sample_weight=None if w is None else w[tr]).predict_proba(XX[~tr])[:, 1]
        r.append("  %-34s  %.3f  (AUC %.3f)" % (nome, quota_catturata(p * contributo_medio[~tr], realizzato[~tr], .5),
                                               roc_auc_score(y[~tr], p)))

    r.append("")
    r.append("DENTRO OGNI PRODOTTO (logistica scelta): quota di contributo e adesione nella meta' migliore / peggiore")
    for prod in sorted(o.prodotto_id.unique()):
        m = (o.prodotto_id == prod).to_numpy()
        k = m.sum() // 2
        q = np.mean([quota_catturata(p[m], realizzato[m], .5) for p in oof_scelta])
        alto = np.mean([y[m][np.argsort(-p[m])[:k]].mean() for p in oof_scelta])
        basso = np.mean([y[m][np.argsort(-p[m])[k:]].mean() for p in oof_scelta])
        r.append("  %s  quota %.3f   adesione %.3f / %.3f" % (prod, q, alto, basso))

    pf = M.dati_abbandono(d)
    Xa, ya = M.matrice_abbandono(pf), pf.chiude.to_numpy()
    r.append("")
    r.append("ABBANDONO · prior gaussiana sui coefficienti (C piccolo = prior piu' forte)")
    for C in (1e4, 1.0, 0.1, 0.01, 0.001):
        p = np.zeros(len(ya))
        for a, b in GroupKFold(5).split(Xa, ya, pf.cliente_id):
            mod = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, C=C)).fit(Xa.iloc[a], ya[a])
            p[b] = mod.predict_proba(Xa.iloc[b])[:, 1]
        r.append("  C=%-7g AUC %.3f   rischio annuo da %.3f a %.3f" % (C, roc_auc_score(ya, p),
                                                                    1 - (1 - p.min()) ** 12, 1 - (1 - p.max()) ** 12))

    testo = "\n".join(r)
    (OUTPUT / "confronto_modelli.txt").write_text(testo + "\n", encoding="utf-8")
    print(testo)


if __name__ == "__main__":
    main()
