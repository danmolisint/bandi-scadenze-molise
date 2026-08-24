#!/usr/bin/env python3
"""
Benchmark OCR su documenti VERI di albo pretorio / bandi molisani.

Risponde a due domande, non una:
  1) quanta parte dei documenti e' scansionata (= richiede OCR)?
  2) su quanti si estrae la SCADENZA senza OCR (= valore gratis)?

La seconda conta piu' della prima: se la maggioranza dei bandi da' la scadenza
in testo nativo, l'OCR diventa un miglioramento incrementale invece che una
precondizione, e la decisione di spesa cambia.

Fonti: adattatori URBI e Halley gia' validati.
"""
import re, sys, json, time, statistics, urllib.request, urllib.error
sys.path.insert(0, ".")
from urbi_adapter import AdattatoreUrbi, trova_scadenze
from halley_adapter import AdattatoreHalley

PAUSA = 1.0
TETTO = 110          # tetto di cortesia sui download

COMUNI_URBI = ["www.comune.casacalenda.cb.it", "www.comune.colliavolturno.is.it"]
COMUNI_HALLEY = ["www.comune.cercemaggiore.cb.it", "www.comune.baranello.cb.it",
                 "www.comune.campomarino.cb.it"]


def classifica(raw):
    if raw[:4] != b"%PDF":
        return {"tipo": "NON-PDF", "pagine": 0, "cpp": 0, "testo": ""}
    import fitz
    try:
        d = fitz.open(stream=raw, filetype="pdf")
    except Exception:
        return {"tipo": "CORROTTO", "pagine": 0, "cpp": 0, "testo": ""}
    t = "\n".join(pg.get_text() for pg in d); n = len(d); d.close()
    cpp = len(t.strip()) / n if n else 0
    tipo = "TESTO" if cpp > 200 else ("SCANSIONE" if cpp < 50 else "MISTO")
    return {"tipo": tipo, "pagine": n, "cpp": round(cpp), "testo": t}


def raccogli():
    """Costruisce la lista di URL da testare, dai due fornitori."""
    urls = []
    for host in COMUNI_URBI:
        try:
            a = AdattatoreUrbi(host); a.scopri()
            nodi = a.albero()
            for nome, v in nodi.items():
                if not re.search(r"bandi di concorso|bandi di gara in corso|sovvenzioni", nome, re.I):
                    continue
                docs, _ = a.documenti(v["nodo"], v["programma"])
                for d in docs:
                    if d.get("genere") and d["genere"] != "FILE":
                        continue          # schede e piattaforme terze: non sono documenti
                    if d["url"]:
                        urls.append({"fornitore": "URBI", "comune": host,
                                     "sezione": nome, "titolo": d["titolo"][:80],
                                     "url": d["url"]})
                time.sleep(PAUSA)
        except Exception as e:
            print(f"  raccolta URBI {host}: {type(e).__name__}")
    for host in COMUNI_HALLEY:
        try:
            a = AdattatoreHalley(host); a.scopri()
            righe = a.elenco("bandi-di-gara/bandi-di-gara/elenco/sezione/attivi")
            for r in righe[:6]:
                try:
                    _, alleg, _ = a.scheda(r["dettaglio"])
                except Exception:
                    continue
                for u in alleg[:4]:
                    urls.append({"fornitore": "Halley", "comune": host,
                                 "sezione": "bandi di gara",
                                 "titolo": max(r["celle"], key=len)[:80], "url": u})
                time.sleep(PAUSA)
        except Exception as e:
            print(f"  raccolta Halley {host}: {type(e).__name__}")
    return urls


def main():
    print("Raccolta URL dai due fornitori…")
    urls = raccogli()
    print(f"  raccolti {len(urls)} documenti candidati\n")
    if not urls:
        print("Nessun documento."); return

    # Campionamento EQUILIBRATO: senza questo i comuni URBI, elencati per primi,
    # saturano il tetto e Halley non viene mai testato (bug della prima esecuzione).
    per_f = {}
    for u in urls:
        per_f.setdefault(u["fornitore"], []).append(u)
    intercalati = []
    for i in range(max(len(v) for v in per_f.values())):
        for f in sorted(per_f):
            if i < len(per_f[f]):
                intercalati.append(per_f[f][i])
    urls = intercalati
    print("  candidati per fornitore:", {k: len(v) for k, v in per_f.items()})

    visti, esiti = set(), []
    for u in urls:
        if len(esiti) >= TETTO:
            break
        if u["url"] in visti:
            continue
        visti.add(u["url"])
        try:
            req = urllib.request.Request(u["url"], headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"})
            raw = urllib.request.urlopen(req, timeout=45).read()
        except Exception as e:
            esiti.append({**u, "tipo": f"FETCH-KO", "errore": type(e).__name__})
            continue
        c = classifica(raw)
        sc = trova_scadenze(c["testo"]) if c["testo"] else []
        esiti.append({**u, "tipo": c["tipo"], "pagine": c["pagine"], "cpp": c["cpp"],
                      "byte": len(raw), "n_scadenze": len(sc),
                      "scadenza": sc[0]["data"] if sc else None})
        if len(esiti) % 10 == 0:
            print(f"  … {len(esiti)} documenti")
        time.sleep(PAUSA)

    # ---- risultati
    from collections import Counter
    tot = len(esiti)
    tipi = Counter(e["tipo"] for e in esiti)
    pdf = [e for e in esiti if e["tipo"] in ("TESTO", "SCANSIONE", "MISTO")]
    print("\n" + "=" * 72); print(f"BENCHMARK OCR — {tot} documenti scaricati"); print("=" * 72)
    print("\n-- composizione --")
    for k, v in tipi.most_common():
        print(f"   {k:<12} {v:>4}  {100*v/tot:>5.1f}%")

    if pdf:
        n = len(pdf)
        scan = sum(1 for e in pdf if e["tipo"] in ("SCANSIONE", "MISTO"))
        p = scan / n
        # intervallo di Wilson al 95%
        z = 1.96
        den = 1 + z*z/n
        centro = (p + z*z/(2*n)) / den
        semi = z*((p*(1-p)/n + z*z/(4*n*n))**0.5) / den
        print(f"\n-- quota che richiede OCR (su {n} PDF validi) --")
        print(f"   {scan}/{n} = {100*p:.1f}%   IC 95%: {100*max(0,centro-semi):.1f}–{100*min(1,centro+semi):.1f}%")

        print("\n-- per fornitore --")
        for f in sorted(set(e["fornitore"] for e in pdf)):
            g = [e for e in pdf if e["fornitore"] == f]
            s = sum(1 for e in g if e["tipo"] in ("SCANSIONE", "MISTO"))
            print(f"   {f:<8} {len(g):>3} pdf   scansioni {s:>3} ({100*s/len(g):.0f}%)")

        print("\n-- LA DOMANDA CHE CONTA: scadenza senza OCR --")
        testo = [e for e in pdf if e["tipo"] == "TESTO"]
        con_sc = [e for e in testo if e["n_scadenze"]]
        print(f"   PDF in testo nativo        : {len(testo):>3}/{n}  ({100*len(testo)/n:.0f}%)")
        print(f"   … con scadenza estraibile  : {len(con_sc):>3}     "
              f"({100*len(con_sc)/len(testo):.0f}% dei nativi, {100*len(con_sc)/n:.0f}% del totale)")
        print(f"   documenti che l'OCR sbloccherebbe : {scan}  ({100*p:.0f}% del totale)")

        pag = [e["pagine"] for e in pdf if e.get("pagine")]
        if pag:
            print(f"\n-- dimensioni --  pagine: mediana {statistics.median(pag):.0f}, "
                  f"media {statistics.mean(pag):.1f}, max {max(pag)}")
            pag_scan = sum(e["pagine"] for e in pdf if e["tipo"] in ("SCANSIONE", "MISTO"))
            print(f"   pagine totali da OCR in questo campione: {pag_scan}")

    with open("ocr_benchmark.json", "w") as f:
        json.dump(esiti, f, indent=2, ensure_ascii=False)
    print("\nDettaglio in spike/ocr_benchmark.json")


if __name__ == "__main__":
    main()
