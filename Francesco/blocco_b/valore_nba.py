"""Blocco B · valore in euro di ogni NBA -> output/nba_valori.csv (contratto con il Blocco A).

valore = valore_commerciale + valore_informazione + valore_relazione, tutto in contributo economico (EUR).
- PROPORRE:      p(adesione) x premio medio del prodotto x coefficiente di contributo del primo anno
- RIPROFILARE / APPROFONDIRE: valore dell'informazione = quanto sale il contributo atteso delle
                 proposte future quando il bisogno e' dichiarato (stimato dal modello di adesione)
- tutte:         quota del valore della relazione = rischio di abbandono x margine annuo delle polizze
                 x anni persi x riduzione dovuta al colloquio, divisa tra le NBA del cliente
valore_prudente = quantile 10% del valore su ricampionamenti bootstrap dei dati storici.

Uso:  python valore_nba.py
"""
import numpy as np
import pandas as pd

from comune import (BISOGNO_PRODOTTO, DATA_RIFERIMENTO, INIZIO_PIANO, IPOTESI, OUTPUT, PRODOTTI,
                    canale_cliente, carica, variabili_adesione)
import modelli as M


def prepara(d):
    """Tutto cio' che non dipende dai parametri stimati."""
    nba, cl, pr = d["nba"], d["clienti"], d["prodotti"].set_index("prodotto_id")
    can = canale_cliente(d)

    # NBA PROPORRE: variabili "prima del contatto"
    prop = nba[nba.azione == "PROPORRE"].copy()
    prop["t0"] = INIZIO_PIANO
    prop["canale"] = prop.cliente_id.map(can)
    X_prop = variabili_adesione(prop, d, prima_del_contatto=True)

    # Clienti con RIPROFILARE/APPROFONDIRE: per ogni prodotto, scenario "prima" e "bisogno dichiarato"
    info = nba[nba.azione != "PROPORRE"].cliente_id.unique()
    griglia = pd.DataFrame([(c, p) for c in info for p in PRODOTTI], columns=["cliente_id", "prodotto_id"])
    griglia["t0"] = INIZIO_PIANO
    griglia["canale"] = griglia.cliente_id.map(can)
    X_prima = variabili_adesione(griglia, d, prima_del_contatto=True)
    X_dopo = X_prima.copy()
    X_dopo["bisogno_dich_coerente"] = 1.0       # il bisogno emerso corrisponde al prodotto proposto
    X_dopo["bisogno_dich_assente"] = 0.0

    # peso di ogni prodotto: il bisogno che emergera' (profilo se c'e', altrimenti mix storico)
    o = d["offerte"]
    mix = o.bisogno_dichiarato.map(BISOGNO_PRODOTTO).value_counts(normalize=True).reindex(PRODOTTI, fill_value=0)
    bis = griglia.cliente_id.map(cl.set_index("cliente_id").bisogno_prioritario.map(BISOGNO_PRODOTTO))
    griglia["peso"] = np.where(bis.notna(), (bis == griglia.prodotto_id).astype(float),
                               griglia.prodotto_id.map(mix))

    # frequenza storica delle proposte: offerte per cliente all'anno
    anni = (o.data_proposta.max() - o.data_proposta.min()).days / 365.25
    offerte_anno = len(o) / cl.cliente_id.nunique() / anni

    # portafoglio attivo a fine novembre 2026 e margine annuo di ogni polizza [IPOTESI]
    pf = M.dati_abbandono(d)
    att = pf[(pf.mese == DATA_RIFERIMENTO.strftime("%Y-%m")) & (pf.attiva_fine_mese == 1)].copy()
    accumulo = att.prodotto_id.isin(["FS", "RC", "PS"])
    att["margine_annuo"] = np.where(
        accumulo,
        att.valore_fine_eur * att.prodotto_id.map(pr.costo_gestione_annuo_pct) / 100,
        att.premio_riferimento_eur * att.prodotto_id.map(pr.coeff_contributo_primo_anno))

    return dict(prop=prop, X_prop=X_prop, griglia=griglia, X_prima=X_prima, X_dopo=X_dopo,
                offerte_anno=offerte_anno, pf=pf, att=att, coeff=pr.coeff_contributo_primo_anno)


def calcola(d, P, fit_ade, premio, fit_abb, ip=IPOTESI):
    """Valore di ogni NBA dati i modelli stimati e le ipotesi."""
    nba, cl = d["nba"], d["clienti"].set_index("cliente_id")
    contributo = premio * P["coeff"].reindex(premio.index)          # contributo atteso se aderisce

    # 1. valore commerciale delle PROPORRE
    prop = P["prop"].copy()
    prop["p_adesione"] = M.prevedi_adesione(fit_ade, P["X_prop"])
    prop["contributo_se_aderisce"] = prop.prodotto_id.map(contributo).to_numpy()
    prop["valore_commerciale"] = prop.p_adesione * prop.contributo_se_aderisce

    # 2. valore dell'informazione per cliente
    g = P["griglia"].copy()
    c = g.prodotto_id.map(contributo).to_numpy()
    delta = np.clip(M.prevedi_adesione(fit_ade, P["X_dopo"]) - M.prevedi_adesione(fit_ade, P["X_prima"]), 0, None)
    g["guadagno"] = g.peso * delta * c
    vi = g.groupby("cliente_id").guadagno.sum() * P["offerte_anno"] * ip["anni_valore_informazione"]
    consenso = cl.consenso_marketing.reindex(vi.index)
    vi = vi * np.where(consenso == 1, 1.0, ip["p_recupero_consenso"])

    # 3. valore della relazione per cliente, diviso tra le sue NBA
    att = P["att"].copy()
    att["rischio_annuo"] = M.rischio_annuo(fit_abb, att)
    perdita = (att.rischio_annuo * att.margine_annuo).groupby(att.cliente_id).sum()
    rel = perdita * ip["anni_margine_persi"] * ip["riduzione_abbandono_colloquio"]
    n_nba = nba.groupby("cliente_id").size()

    out = nba[["nba_id", "cliente_id", "consulente_id", "azione", "prodotto_id", "prerequisito",
               "produzione_attesa_90g_eur"]].copy()
    out = out.merge(prop[["nba_id", "p_adesione", "contributo_se_aderisce", "valore_commerciale"]],
                    on="nba_id", how="left")
    out["valore_commerciale"] = out.valore_commerciale.fillna(0)
    out["valore_informazione"] = np.where(out.azione == "PROPORRE", 0,
                                          out.cliente_id.map(vi).fillna(0))
    out["valore_relazione"] = (out.cliente_id.map(rel).fillna(0) / out.cliente_id.map(n_nba)).to_numpy()
    out["valore_atteso"] = out.valore_commerciale + out.valore_informazione + out.valore_relazione

    # valore delle proposte sbloccate da una RIPROFILARE: solo informativo, NON sommato
    # (l'ottimizzatore lo cattura gia' con il vincolo di prerequisito)
    sbl = out[out.prerequisito.notna()].groupby("cliente_id").valore_atteso.sum()
    out["valore_sbloccato_info"] = np.where(out.azione == "RIPROFILARE",
                                            out.cliente_id.map(sbl).fillna(0), 0)
    return out


def bootstrap(d, P, rng, B, pesi):
    """Ristima i tre modelli su dati ricampionati e restituisce B colonne di valore_atteso."""
    X, y, _ = M.dati_adesione(d)
    em = M.dati_premio(d)
    pf = P["pf"]
    polizze = pf.polizza_id.unique()
    per_pol = pf.groupby("polizza_id").indices
    valori = []
    for b in range(B):
        i = rng.integers(0, len(y), len(y))
        fit_ade = M.stima_adesione(X.iloc[i].reset_index(drop=True), y[i], pesi[i])
        prem = M.stima_premio(pd.concat([g.iloc[rng.integers(0, len(g), len(g))]
                                         for _, g in em.groupby("prodotto_id")]))
        scelte = rng.choice(polizze, len(polizze), replace=True)
        righe = np.concatenate([per_pol[p] for p in scelte])
        fit_abb = M.stima_abbandono(pf.iloc[righe].reset_index(drop=True))
        valori.append(calcola(d, P, fit_ade, prem, fit_abb).valore_atteso.to_numpy())
    return np.column_stack(valori)


def main():
    OUTPUT.mkdir(exist_ok=True)
    d = carica()
    P = prepara(d)
    X, y, _ = M.dati_adesione(d)
    pesi, diagnostica = M.pesi_selezione(d)                 # correzione del bias di selezione
    fit_ade = M.stima_adesione(X, y, pesi)
    fit_non_pesato = M.stima_adesione(X, y)
    premio = M.stima_premio(M.dati_premio(d))
    fit_abb = M.stima_abbandono(P["pf"])

    out = calcola(d, P, fit_ade, premio, fit_abb)
    rng = np.random.default_rng(2026)
    boot = bootstrap(d, P, rng, IPOTESI["n_bootstrap"], pesi)
    out["valore_prudente"] = np.minimum(np.quantile(boot, IPOTESI["quantile_prudente"], axis=1),
                                        out.valore_atteso)

    out[["nba_id", "valore_atteso", "valore_prudente"]].round(2).to_csv(OUTPUT / "nba_valori.csv", index=False)
    out.round(4).to_csv(OUTPUT / "nba_valori_dettaglio.csv", index=False)

    # parametri stimati, per la nota metodologica
    pd.DataFrame({"coef": fit_ade.params, "err_std": fit_ade.bse, "p_value": fit_ade.pvalues,
                  "coef_senza_correzione": fit_non_pesato.params}).round(4) \
        .to_csv(OUTPUT / "coefficienti_adesione.csv")
    senza = calcola(d, P, fit_non_pesato, premio, fit_abb)
    (OUTPUT / "bias_selezione.txt").write_text(
        "CORREZIONE DEL BIAS DI SELEZIONE (pesi di probabilita' inversa)\n"
        f"  AUC del modello 'chi riceve un'offerta nel mese': {diagnostica['auc_chi_riceve']:.3f} (0,5 = a caso)\n"
        f"  p-value del modello 'quale prodotto viene proposto': {diagnostica['p_value_prodotto']:.4f}\n"
        f"  campione efficace dopo i pesi: {diagnostica['campione_efficace']:.0f} offerte su {len(y)}\n"
        f"  pesi da {pesi.min():.2f} a {pesi.max():.2f}\n"
        f"  correlazione di rango dei valori NBA con / senza correzione: "
        f"{out.valore_atteso.corr(senza.valore_atteso, method='spearman'):.3f}\n"
        f"  valore totale con / senza correzione: {out.valore_atteso.sum():.0f} / {senza.valore_atteso.sum():.0f} EUR\n",
        encoding="utf-8")
    pd.DataFrame({"coef": fit_abb.params, "err_std": fit_abb.bse, "p_value": fit_abb.pvalues}).round(4) \
        .to_csv(OUTPUT / "coefficienti_abbandono.csv")
    pd.DataFrame({"premio_medio": premio, "coeff": P["coeff"].reindex(premio.index),
                  "contributo_se_aderisce": premio * P["coeff"].reindex(premio.index)}).round(4) \
        .to_csv(OUTPUT / "premio_per_prodotto.csv")

    # sensibilita' alle ipotesi: quanto cambia la classifica delle NBA
    righe = []
    for k, alternative in {"riduzione_abbandono_colloquio": [0.10, 0.20],
                           "anni_margine_persi": [1, 5],
                           "anni_valore_informazione": [0.5, 2],
                           "p_recupero_consenso": [0.10, 0.50]}.items():
        for v in alternative:
            ip = dict(IPOTESI, **{k: v})
            alt = calcola(d, P, fit_ade, premio, fit_abb, ip)
            righe.append({"ipotesi": k, "base": IPOTESI[k], "valore_provato": v,
                          "spearman_classifica": round(out.valore_atteso.corr(alt.valore_atteso, method="spearman"), 3),
                          "totale_eur": round(alt.valore_atteso.sum()),
                          "quota_attivita_informative": round(alt.loc[alt.azione != "PROPORRE", "valore_atteso"].sum() / alt.valore_atteso.sum(), 3)})
    pd.DataFrame(righe).to_csv(OUTPUT / "sensibilita.csv", index=False)

    s = out.groupby("azione")[["valore_commerciale", "valore_informazione", "valore_relazione",
                               "valore_atteso", "valore_prudente"]].agg(["mean", "sum"]).round(1)
    s.to_csv(OUTPUT / "sintesi_per_azione.csv")
    print(s.T)
    print("offerte per cliente all'anno:", round(P["offerte_anno"], 3))


if __name__ == "__main__":
    main()
