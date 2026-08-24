#!/usr/bin/env python3
"""
Sweep di rilevamento su tutti i comuni del gazetteer.

Risponde alla domanda che conta prima di lanciare l'ingestione completa:
quanti comuni sappiamo davvero raggiungere, e con quale adattatore?

E' letto-solo e parallelo (host diversi, nessun martellamento su un singolo
server). Scrive `data/rilevamento.json`, che l'ingestione poi consuma.
"""
import sys, json, pathlib, time
from concurrent.futures import ThreadPoolExecutor, as_completed

RADICE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "spike"))
sys.path.insert(0, str(RADICE / "pipeline"))
from ingest import rileva_adattatore

PARALLELI = 8


def main():
    comuni = json.loads((RADICE / "data" / "gazetteer_comuni.json").read_text())
    print(f"rilevamento su {len(comuni)} comuni, {PARALLELI} in parallelo…\n")
    esiti, fatti = [], 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=PARALLELI) as ex:
        futuri = {ex.submit(rileva_adattatore, c["sito"]): c for c in comuni if c.get("sito")}
        for f in as_completed(futuri):
            c = futuri[f]
            try:
                ad, perche = f.result()
            except Exception as e:
                ad, perche = None, f"eccezione {type(e).__name__}"
            esiti.append({**c, "adattatore": ad, "motivo": perche})
            fatti += 1
            if fatti % 20 == 0:
                print(f"  … {fatti}/{len(comuni)}  ({time.time()-t0:.0f}s)")

    esiti.sort(key=lambda e: (e["adattatore"] or "zz", e["nome"]))
    (RADICE / "data" / "rilevamento.json").write_text(
        json.dumps(esiti, indent=1, ensure_ascii=False))

    from collections import Counter
    conta = Counter(e["adattatore"] or "NON RILEVATO" for e in esiti)
    print("\n" + "=" * 66)
    print(f"RILEVAMENTO — {len(esiti)} comuni in {time.time()-t0:.0f}s")
    print("=" * 66)
    for k, v in conta.most_common():
        print(f"   {k:<18} {v:>4}   {100*v/len(esiti):>5.1f}%")
    coperti = sum(v for k, v in conta.items() if k != "NON RILEVATO")
    print(f"\n   COPERTURA: {coperti}/{len(esiti)} = {100*coperti/len(esiti):.1f}%")

    print("\n-- motivi del rilevamento --")
    for k, v in Counter(e["motivo"] for e in esiti if e["adattatore"]).most_common():
        print(f"   {v:>4}  {k}")
    print("\n-- non rilevati --")
    for k, v in Counter(e["motivo"] for e in esiti if not e["adattatore"]).most_common():
        print(f"   {v:>4}  {k}")
    print("\n   elenco:")
    for e in esiti:
        if not e["adattatore"]:
            print(f"     {e['nome']:<28} {e['sito']}")
    print("\nMappa in data/rilevamento.json")


if __name__ == "__main__":
    main()
