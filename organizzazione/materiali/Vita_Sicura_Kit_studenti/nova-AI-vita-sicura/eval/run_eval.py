"""
Valutazione del routing e della latenza del grafo.

    python eval/run_eval.py                       # tutti i casi
    python eval/run_eval.py --ids prod-01 cli-01  # solo alcuni
    python eval/run_eval.py --sleep 5             # pausa tra i casi (rate limit free tier)

Per ogni caso apre una conversazione nuova, invia i turni e confronta l'agente chiamato
all'ultimo turno con `agente_atteso` (match sul prefisso: "client_graph" accetta
"client_graph_note_agent"). I casi con `chiarimento_atteso` / `bloccato_atteso` vanno
verificati anche a mano leggendo la risposta: il report la stampa.
Risultati completi in logs/eval_<timestamp>.jsonl.
"""
import argparse
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from nova_deluxe.chat import ChatSession, build_graph  # noqa: E402

GUARDRAILS_MARKER = "non è conforme alla nostra policy"


def load_cases(path: Path, ids=None):
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [c for c in cases if not ids or c["id"] in ids]


def agent_ok(called: str, expected: list) -> bool:
    return "*" in expected or any(called.startswith(e) for e in expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(ROOT / "eval" / "casi_routing.jsonl"))
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--sleep", type=float, default=0.0)
    args = parser.parse_args()

    graph = build_graph()
    cases = load_cases(Path(args.cases), args.ids)
    results = []

    for case in cases:
        chat = ChatSession(graph, cdagente=case.get("cdagente", "100001"))
        error = None
        turn = None
        try:
            for message in case["turni"]:
                turn = chat.send(message)
        except Exception as e:
            error = f"{type(e).__name__}: {e}"

        called = turn.called_agent if turn and not error else "ERRORE"
        blocked = bool(turn and GUARDRAILS_MARKER in turn.text)
        ok = (not error) and agent_ok(called, case["agente_atteso"])
        if case.get("bloccato_atteso"):
            ok = ok and blocked
        res = {
            "id": case["id"], "categoria": case["categoria"], "ok": ok, "agente": called,
            "atteso": case["agente_atteso"], "bloccato": blocked,
            "latenza_ultimo_turno": round(turn.latency, 2) if turn else None,
            "latenza_totale": round(sum(t.latency for t in chat.history), 2),
            "nodi_ultimo_turno": [n for n, _ in turn.node_timings] if turn else [],
            "risposta": turn.text if turn else None, "errore": error,
            "chiarimento_atteso": case.get("chiarimento_atteso", False),
        }
        results.append(res)
        flag = "OK " if ok else "KO "
        print(f"{flag} {case['id']:8} {called:38} {res['latenza_ultimo_turno'] or 0:5.1f}s  {case['turni'][-1][:55]}")
        if case.get("chiarimento_atteso"):
            print(f"      [verifica a mano: deve chiedere chiarimento] {(res['risposta'] or '')[:160]!r}")
        if error:
            print(f"      errore: {error}")
        time.sleep(args.sleep)

    n_ok = sum(r["ok"] for r in results)
    latencies = [r["latenza_ultimo_turno"] for r in results if r["latenza_ultimo_turno"] is not None]
    print(f"\nRouting corretto: {n_ok}/{len(results)} ({n_ok / max(len(results), 1):.0%})")
    if latencies:
        print(f"Latenza ultimo turno: media {statistics.mean(latencies):.1f}s, "
              f"mediana {statistics.median(latencies):.1f}s, max {max(latencies):.1f}s")

    out = ROOT / "logs" / f"eval_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n", encoding="utf-8")
    print(f"Dettaglio: {out}")


if __name__ == "__main__":
    main()
