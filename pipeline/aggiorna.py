#!/usr/bin/env python3
"""
Ciclo di aggiornamento — quello che girerebbe da solo, ogni notte.

Deve essere sicuro da rilanciare all'infinito: se non e' cambiato niente non
deve succedere niente. La prova che funziona non e' "ha girato", e'
**la seconda esecuzione non produce nulla di nuovo**.

Fa quattro cose, in ordine:
  1. ritenta il rilevamento SOLO sui comuni scoperti o in errore
  2. ingestione incrementale (dedup per url_hash e contenuto_hash)
  3. salto atto -> bando sulla finestra recente
  4. rapporto di salute: cosa e' cambiato, cosa e' rotto, cosa tace

Uso: python3 pipeline/aggiorna.py [--comuni N] [--giorni N]
"""
import sys, json, time, pathlib, subprocess, datetime

RADICE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "spike"))
sys.path.insert(0, str(RADICE / "pipeline"))
from store import Store


def istantanea(st):
    q = lambda s: st.q(s).fetchone()[0]
    return {
        "documenti": q("SELECT count(*) FROM documento"),
        "fatti": q("SELECT count(*) FROM fatto"),
        "bandi_aperti": q("SELECT count(*) FROM bandi_aperti"),
        "coda": q("SELECT count(*) FROM coda_revisione"),
        "fonti_ok": q("SELECT count(*) FROM fonte WHERE ultimo_esito='ok'"),
        "fonti_errore": q("SELECT count(*) FROM fonte WHERE ultimo_esito='errore'"),
        "fonti_vuote": q("SELECT count(*) FROM fonte WHERE ultimo_esito='vuoto'"),
    }


def rapporto_salute(st, prima, dopo, durata):
    r = []
    r.append(f"# Rapporto di aggiornamento — {datetime.datetime.now():%Y-%m-%d %H:%M}")
    r.append(f"\nDurata: {durata:.0f}s\n")
    r.append("| | prima | dopo | delta |")
    r.append("|---|---|---|---|")
    for k in prima:
        d = dopo[k] - prima[k]
        segno = f"+{d}" if d > 0 else (str(d) if d else "—")
        r.append(f"| {k} | {prima[k]} | {dopo[k]} | **{segno}** |")

    # allarmi: cio' che un umano deve guardare
    allarmi = []
    err = st.q("""SELECT c.nome, f.adattatore, substr(s.messaggio,1,70)
                  FROM fonte f JOIN comune c ON c.istat=f.comune_istat
                  LEFT JOIN scansione s ON s.id=(SELECT max(id) FROM scansione WHERE fonte_id=f.id)
                  WHERE f.ultimo_esito='errore' ORDER BY c.nome""").fetchall()
    if err:
        allarmi.append(f"**{len(err)} fonti in errore**")
        for e in err[:10]:
            allarmi.append(f"  - {e[0]} ({e[1]}): {e[2]}")

    # fonti che tacciono da troppo: il segnale che un adattatore si e' rotto
    mute = st.q("""SELECT c.nome, f.adattatore, f.ultima_scansione
                   FROM fonte f JOIN comune c ON c.istat=f.comune_istat
                   WHERE f.ultima_scansione IS NOT NULL
                     AND f.ultima_scansione < datetime('now','-7 day')
                   ORDER BY f.ultima_scansione LIMIT 10""").fetchall()
    if mute:
        allarmi.append(f"\n**{len(mute)} fonti non aggiornate da oltre 7 giorni**")
        for m in mute[:5]:
            allarmi.append(f"  - {m[0]} ({m[1]}) — ultima: {m[2]}")

    # scadenze che stanno per scadere e sono ancora in coda: urgenza reale
    urgenti = st.q("""SELECT c.nome, f.valore_data, substr(d.titolo,1,44)
                      FROM fatto f JOIN documento d ON d.id=f.documento_id
                      JOIN comune c ON c.istat=d.comune_istat
                      WHERE f.stato='da_rivedere' AND f.tipo='scadenza'
                        AND f.valore_data BETWEEN date('now') AND date('now','+14 day')
                      ORDER BY f.valore_data""").fetchall()
    if urgenti:
        allarmi.append(f"\n**{len(urgenti)} scadenze entro 14 giorni ancora da rivedere** ⚠️")
        for u in urgenti:
            allarmi.append(f"  - {u[1]}  {u[0]}: {u[2]}")

    r.append("\n## Allarmi\n")
    r.extend(allarmi if allarmi else ["Nessuno."])
    return "\n".join(r)


def main():
    args = sys.argv[1:]
    comuni = args[args.index("--comuni") + 1] if "--comuni" in args else None
    giorni = args[args.index("--giorni") + 1] if "--giorni" in args else "60"

    t0 = time.time()
    st = Store()
    prima = istantanea(st)
    print(f"stato iniziale: {prima}\n")

    py = sys.executable
    # NB: `ingest.py` non accetta `--comuni`; passarglielo non filtrava nulla e
    # il ciclo di prova partiva su tutti i 128 comuni (~2h), andando in timeout.
    # Il limite si applica dove esiste davvero.
    passi = [
        ("ingestione incrementale",
         [py, "-u", str(RADICE / "pipeline" / "ingest.py"), "--tutti"]),
        ("salto atto → bando",
         [py, "-u", str(RADICE / "pipeline" / "collega_atti.py"), "--giorni", giorni]
         + (["--comuni", comuni] if comuni else [])),
        ("recupero documenti chiusi",
         [py, "-u", str(RADICE / "pipeline" / "recupera.py"), "--limite", "200"]),
        ("messaggio", [py, "-u", str(RADICE / "pipeline" / "messaggio.py"), "--giorni", "60"]),
        ("pagina pubblica", [py, "-u", str(RADICE / "pipeline" / "sito.py"), "--giorni", "90"]),
        ("email settimanale", [py, "-u", str(RADICE / "pipeline" / "invia_email.py")]),
    ]
    for nome, cmd in passi:
        print(f"── {nome}")
        p = subprocess.run(cmd, cwd=str(RADICE), capture_output=True, text=True)
        code = p.returncode
        ultime = [l for l in p.stdout.strip().splitlines() if l.strip()][-3:]
        for l in ultime:
            print("   " + l[:100])
        print(f"   exit={code}\n")

    # riclassificazione: i fatti nuovi nascono con la confidenza dell'estrattore,
    # non con quella del classificatore semantico
    try:
        sys.path.insert(0, str(RADICE / "pipeline"))
        from classifica_scadenze import classifica
        for fid, ctx in st.q("SELECT id,contesto FROM fatto WHERE tipo='scadenza'").fetchall():
            e, conf, _ = classifica(ctx)
            stato = ("auto" if conf >= 0.80 else "da_rivedere") if e == "presentazione" \
                    else ("scartato" if e == "altro" else "da_rivedere")
            st.q("UPDATE fatto SET stato=?,confidenza=?,priorita=? WHERE id=?",
                 (stato, conf, (0.0 if e == "altro" else 1.0 - conf), fid))
        st.commit()
    except Exception as e:
        print(f"   riclassificazione KO: {type(e).__name__}")

    dopo = istantanea(st)
    testo = rapporto_salute(st, prima, dopo, time.time() - t0)
    (RADICE / "data" / "ultimo_aggiornamento.md").write_text(testo)
    print(testo)


if __name__ == "__main__":
    main()
