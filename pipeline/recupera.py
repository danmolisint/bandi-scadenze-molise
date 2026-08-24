#!/usr/bin/env python3
"""
Recupero: apre i documenti gia' in archivio ma mai scaricati.

Serve perche' l'ingestione e' idempotente: un documento visto una volta non
viene riaperto, quindi allargare il triage a posteriori non basta — i documenti
gia' registrati resterebbero chiusi per sempre.

Qui il filtro di sezione ha gia' fatto il lavoro (Bandi di concorso,
Sovvenzioni, Bandi di gara), quindi si apre tutto cio' che e' rimasto chiuso.
"""
import re, sys, time, pathlib
RADICE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "spike")); sys.path.insert(0, str(RADICE / "pipeline"))
from store import Store
from ingest import _scarica, _classifica, registra_contenuto, estrai_e_salva
from classifica_scadenze import classifica

PAUSA = 0.8


def main():
    limite = int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else 400
    st = Store()
    righe = st.q("""SELECT d.id, d.url, d.sezione, d.titolo FROM documento d
                    WHERE d.genere='FILE' AND d.estrazione IS NULL
                    ORDER BY d.id""").fetchall()[:limite]
    print(f"{len(righe)} documenti da aprire\n")
    aperti = falliti = doppioni = fatti = 0
    for i, (did, url, sez, tit) in enumerate(righe, 1):
        try:
            raw, _h = _scarica(url)
        except Exception as e:
            st.q("UPDATE documento SET estrazione='ERRORE' WHERE id=?", (did,))
            falliti += 1
            continue
        d = _classifica(raw)
        st.q("UPDATE documento SET estrazione=?, pagine=?, byte=? WHERE id=?",
             (d["tipo"], d.get("pagine"), len(raw), did))
        aperti += 1
        if registra_contenuto(st, did, d.get("testo", "")):
            doppioni += 1
        else:
            fatti += estrai_e_salva(st, did, d.get("testo", ""), "regole/v2")
        if i % 25 == 0:
            st.commit()
            print(f"  … {i}/{len(righe)}  aperti {aperti}, falliti {falliti}, fatti {fatti}")
        time.sleep(PAUSA)
    st.commit()

    # riclassifica tutto con il classificatore semantico
    n = {"presentazione": 0, "altro": 0, "incerto": 0}
    for fid, ctx in st.q("SELECT id,contesto FROM fatto WHERE tipo='scadenza'").fetchall():
        esito, conf, _ = classifica(ctx)
        n[esito] += 1
        stato = ("auto" if conf >= 0.80 else "da_rivedere") if esito == "presentazione" \
                else ("scartato" if esito == "altro" else "da_rivedere")
        st.q("UPDATE fatto SET stato=?, confidenza=?, priorita=?, estrattore=? WHERE id=?",
             (stato, conf, (0.0 if esito == "altro" else 1.0 - conf),
              "regole/v2-classificate", fid))
    st.commit()

    print(f"\naperti {aperti} | falliti {falliti} | doppioni {doppioni} | fatti nuovi {fatti}")
    print("classificazione:", n)
    print("\nBANDI APERTI:", st.q("SELECT count(*) FROM bandi_aperti").fetchone()[0])
    for r in st.q("""SELECT comune,scadenza,confidenza,substr(titolo,1,46)
                     FROM bandi_aperti ORDER BY scadenza""").fetchall():
        print(f"   {r[1]}  {r[0]:<18} conf {r[2]:.2f}  {r[3]}")


if __name__ == "__main__":
    main()
