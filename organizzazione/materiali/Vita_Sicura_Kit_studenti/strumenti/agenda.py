"""Verifica o consulta un piano CSV con i dati simulati di Vita Sicura."""
import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

DATI = Path(__file__).resolve().parents[1] / 'dati'

def tabella(path, richieste=()):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        assenti = set(richieste) - set(reader.fieldnames or [])
        if assenti:
            raise ValueError(f"{path.name}: colonne mancanti {', '.join(sorted(assenti))}")
        return list(reader)

def minuti(inizio, fine):
    return int((fine - inizio).total_seconds() // 60)

def viaggio(zone, origine, destinazione):
    if origine == destinazione:
        return 0
    lat1, lon1 = zone[origine]
    lat2, lon2 = zone[destinazione]
    km = math.hypot((lat1-lat2)*111, (lon1-lon2)*79) * 1.3
    return 5 * math.ceil((km/35*60 + 8)/5)

def percorso(eventi, turni, base, zone, errori):
    luogo, ultima_fine, totale = base, turni[0][0], 0
    rientro = dict(inizio=turni[-1][1], fine=turni[-1][1], zona_id=base, id='rientro')
    for e in sorted(eventi, key=lambda x:x['inizio']) + [rientro]:
        destinazione = e['zona_id'] or luogo
        durata = viaggio(zone, luogo, destinazione)
        disponibile = max(minuti(max(ultima_fine, a), min(e['inizio'], b)) for a,b in turni)
        if ultima_fine > e['inizio']:
            errori.append(f"{e['id']}: sovrapposizione il {e['inizio']:%d/%m}")
        elif durata > 0 and disponibile < durata:
            errori.append(f"{e['id']}: tempo di viaggio insufficiente il {e['inizio']:%d/%m}")
        totale += durata
        ultima_fine, luogo = e['fine'], destinazione
    return totale

def analizza(path):
    clienti = {r['cliente_id']:r for r in tabella(DATI/'profilazione_clienti.csv')}
    nba = {r['nba_id']:r for r in tabella(DATI/'nba.csv')}
    zone = {r['zona_id']:(float(r['lat_zona']),float(r['lon_zona'])) for r in clienti.values()}
    turni, basi, disponibilita = defaultdict(list), {}, defaultdict(list)
    esistenti, nuovi = defaultdict(list), defaultdict(list)
    righe = []
    errori, note = [], []
    for r in tabella(DATI/'agenda_rete.csv'):
        a, b = datetime.fromisoformat(r['inizio']), datetime.fromisoformat(r['fine'])
        key = (r['consulente_id'], a.date())
        if r['tipo'] == 'ORARIO_RETE':
            turni[key].append((a,b))
            basi[key] = r['zona_id']
        elif r['tipo'] == 'DISPONIBILITA_CLIENTE':
            disponibilita[r['cliente_id']].append((a,b))
        elif r['tipo'] == 'IMPEGNO':
            esistenti[key].append(dict(inizio=a,fine=b,zona_id=r['zona_id'],id=r['appuntamento_id']))
            righe.append(dict(id=r['appuntamento_id'], consulente_id=key[0], cliente_id=r['cliente_id'],
                              inizio=r['inizio'], fine=r['fine'], modalita=r['modalita'], stato='CONFERMATO',
                              tipo='IMPEGNO', azione=''))
    usate, settimane = set(), set()
    azioni = defaultdict(list)
    prerequisiti = []
    produzione = 0.0
    for r in tabella(path, ('nba_id','inizio','modalita','stato')):
        nid, stato = r['nba_id'], r['stato']
        if nid not in nba or nid in usate:
            errori.append(f'{nid}: NBA sconosciuta o duplicata')
            continue
        usate.add(nid)
        if stato == 'RIFIUTATO':
            continue
        n = nba[nid]
        if stato not in ('PROPOSTO','CONFERMATO') or r['modalita'] not in ('PRESENZA','REMOTO'):
            errori.append(f'{nid}: stato o modalità non ammessi')
            continue
        try:
            a = datetime.strptime(r['inizio'],'%Y-%m-%dT%H:%M')
        except (ValueError,TypeError):
            errori.append(f'{nid}: usare data e ora nel formato AAAA-MM-GGTHH:MM')
            continue
        b = a + timedelta(minutes=int(n['durata_minuti']))
        cid, aid = n['cliente_id'], n['consulente_id']
        key, settimana = (aid, a.date()), (cid, a.date().isocalendar()[:2])
        if settimana in settimane:
            errori.append(f'{nid}: seconda attività proposta allo stesso cliente nella settimana')
        settimane.add(settimana)
        if not n['prima_data'] <= a.date().isoformat() <= n['ultima_data']:
            errori.append(f'{nid}: data fuori finestra NBA')
        if not any(start <= a and b <= end for start,end in turni.get(key,())):
            errori.append(f'{nid}: fuori orario di lavoro o sovrapposizione con la pausa')
        finestre = disponibilita[cid]
        if finestre and not any(start <= a and b <= end for start,end in finestre):
            errori.append(f'{nid}: fuori disponibilità dichiarata dal cliente')
        if not finestre and stato == 'PROPOSTO':
            note.append(f'{nid}: disponibilità da confermare con il cliente')
        if n['azione'] == 'PROPORRE' and clienti[cid]['consenso_marketing'] != '1':
            errori.append(f'{nid}: manca il consenso commerciale previsto dal caso')
        if n['prerequisito']:
            prerequisiti.append((nid, cid, n['prerequisito'], a))
        azioni[cid,n['azione']].append(b)
        zona = clienti[cid]['zona_id'] if r['modalita'] == 'PRESENZA' else ''
        nuovi[key].append(dict(inizio=a,fine=b,zona_id=zona,id=nid))
        produzione += float(n['produzione_attesa_90g_eur'])
        righe.append(dict(id=nid,consulente_id=aid,cliente_id=cid,inizio=r['inizio'],
                          fine=b.isoformat(timespec='minutes'),modalita=r['modalita'],stato=stato,
                          tipo='NBA',azione=n['azione']))
    for nid,cid,tipo,inizio in prerequisiti:
        if not any(fine <= inizio for fine in azioni[cid,tipo]):
            errori.append(f'{nid}: manca una precedente attività {tipo}')
        else:
            note.append(f'{nid}: verificare esito e completamento del prerequisito prima della proposta commerciale')
    prima, dopo = 0, 0
    for key, aggiunte in nuovi.items():
        if key not in turni:
            continue
        orario = sorted(turni[key])
        prima += percorso(esistenti[key], orario, basi[key], zone, errori)
        dopo += percorso(esistenti[key]+aggiunte, orario, basi[key], zone, errori)
    report = dict(valido=not errori, errori=errori, note=note,
                  nuove_attivita=sum(map(len,nuovi.values())),
                  produzione_attesa_90g_eur=round(produzione,2) if not errori else None,
                  minuti_viaggio_aggiuntivi=dopo-prima if not errori else None)
    return report, sorted(righe,key=lambda r:(r['consulente_id'],r['inizio']))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('comando', choices=('verifica','leggi'))
    parser.add_argument('piano', type=Path)
    parser.add_argument('--consulente')
    parser.add_argument('--settimana', type=date.fromisoformat, help='lunedì in formato AAAA-MM-GG')
    args = parser.parse_args()
    if args.settimana and args.settimana.weekday() != 0:
        parser.error('indicare il lunedì della settimana')
    try:
        report, righe = analizza(args.piano)
    except (OSError,ValueError,csv.Error) as exc:
        parser.exit(2, f'Impossibile leggere i dati: {exc}\n')
    output = report
    if args.comando == 'leggi' and report['valido']:
        output = [r for r in righe if (not args.consulente or r['consulente_id']==args.consulente)
                  and (not args.settimana or args.settimana <= date.fromisoformat(r['inizio'][:10]) < args.settimana+timedelta(days=7))]
    print(json.dumps(output,indent=2,ensure_ascii=False))
    return 0 if report['valido'] else 2

if __name__ == '__main__':
    raise SystemExit(main())
