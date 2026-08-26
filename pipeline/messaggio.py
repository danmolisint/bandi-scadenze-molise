#!/usr/bin/env python3
"""
Genera il messaggio settimanale — l'uscita dell'MVP.

Regole di prodotto, non estetiche:
  * si mostra SOLO cio' che ha passato il gate (stato auto/confermato);
  * ogni voce porta il LINK ALL'ATTO: non si afferma, si indica la fonte;
  * si dichiara che l'estrazione e' automatica (legge 132/2025) e si invita
    a verificare — la fiducia sta nella tracciabilita', non nella promessa;
  * niente voci scadute: la vista `bandi_aperti` filtra da sola.

Uso: python3 pipeline/messaggio.py [--giorni N]
"""
import sys, pathlib, datetime, sqlite3, re

RADICE = pathlib.Path(__file__).resolve().parent.parent
MESI = ("gennaio febbraio marzo aprile maggio giugno luglio agosto "
        "settembre ottobre novembre dicembre").split()


def data_lunga(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {MESI[d.month-1]}"


def pulisci(t):
    """Toglie il guscio burocratico e lascia la cosa.

    Gli oggetti degli atti arrivano con davanti l'ufficio e il numero di
    protocollo — «Direzione autonoma ambito territoriale sociale reg.gen. 3300
    del 14/08/2026 AVVISO PUBBLICO PER…». Per chi legge e' rumore che nasconde
    l'unica parte che gli interessa.
    """
    originale = re.sub(r"\s+", " ", t or "").strip()
    t = originale
    # via il protocollo e la data di registro
    t = re.sub(r"\b(reg\.?\s*gen\.?|num\.?\s*part\.?|n\.)\s*\d+\s*(del\s*[0-3]?\d[/\-.][01]?\d[/\-.]\d{2,4})?\s*",
               " ", t, flags=re.I)
    # via l'ufficio emittente, quando precede l'avviso vero.
    # Ma solo se resta una frase sensata: tagliare a meta' produce mostri tipo
    # «E relativi allegati (Allegati A, B e C) per la co-progettazione…».
    senza_protocollo = t          # ripiego: ripulita dal protocollo, non grezza
    tagliato = re.sub(r"^.{0,80}?(?=avviso pubblico|bando di|avviso di|avviso\b)", "", t, flags=re.I)
    if tagliato and not re.match(r"^(e|ed|o|che|il|la|di|per|con|dei|delle)\b", tagliato, re.I):
        t = tagliato
    t = re.sub(r"^(avviso pubblico per l['’]|avviso pubblico per la |avviso pubblico|bando di concorso per l['’]|bando|avviso)\s*",
               "", t, flags=re.I).strip(" -–:")
    # le maiuscole urlate degli atti si ammorbidiscono
    if t and sum(c.isupper() for c in t) > len(t) * 0.7:
        t = t.capitalize()
    if not t or re.match(r"^(e|ed|o|che|relativ)\b", t, re.I) or len(t) < 12:
        t = senza_protocollo or re.sub(r"\s+", " ", originale).strip()  # prolisso, non monco
    t = re.sub(r"\s{2,}", " ", t).strip(" -–:")
    if len(t) > 150:
        t = t[:147].rsplit(" ", 1)[0] + "…"
    return t[:1].upper() + t[1:] if t else t


def main():
    giorni = int(sys.argv[sys.argv.index("--giorni") + 1]) if "--giorni" in sys.argv else 60
    filtro = (sys.argv[sys.argv.index("--comuni") + 1].split(",")
              if "--comuni" in sys.argv else None)
    cx = sqlite3.connect(RADICE / "data" / "molise.db")
    oggi = datetime.date.today()
    righe = cx.execute("""SELECT comune, scadenza, titolo, fonte_url, confidenza
                          FROM bandi_aperti
                          WHERE scadenza <= date('now', ?)
                          ORDER BY scadenza, comune""", (f"+{giorni} day",)).fetchall()
    if filtro:
        righe = [r for r in righe if any(f.lower() in r[0].lower() for f in filtro)]

    # Stessa misura, due fonti: l'avviso sul sito e la determina che l'ha
    # attivata. Per chi legge e' la stessa scadenza scritta due volte.
    # Si tiene UNA riga per (comune, scadenza), preferendo la fonte leggibile
    # da un umano — una pagina, non un allegato firmato.
    def leggibilita(r):
        url = r[3] or ""
        punti = 0
        if "attachment.php" in url or "fecore" in url:
            punti -= 3                       # PDF firmato di una determina
        if "/novita/" in url or "/news/" in url:
            punti += 3                       # pagina pubblica dell'avviso
        if url.lower().endswith(".pdf"):
            punti += 1                       # un PDF diretto va comunque bene
        punti -= len(r[2] or "") / 500       # a parita', il titolo piu' asciutto
        return punti

    migliori = {}
    for r in righe:
        k = (r[0], r[1])
        if k not in migliori or leggibilita(r) > leggibilita(migliori[k]):
            migliori[k] = r
    righe = sorted(migliori.values(), key=lambda r: (r[1], r[0]))

    out = []
    intestazione = ("📌 SCADENZE APERTE — " + " e ".join(filtro)) if filtro \
                   else "📌 SCADENZE APERTE NEI COMUNI DEL MOLISE"
    out.append(intestazione)
    out.append(f"aggiornato al {oggi.day} {MESI[oggi.month-1]} {oggi.year}\n")

    if not righe:
        out.append("Questa settimana non risultano scadenze aperte nei comuni monitorati.")
    else:
        for comune, scad, titolo, url, conf in righe:
            giorni_res = (datetime.date.fromisoformat(scad) - oggi).days
            urgenza = "🔴" if giorni_res <= 7 else ("🟠" if giorni_res <= 20 else "🟢")
            quando = ("scade OGGI" if giorni_res == 0
                      else "scade DOMANI" if giorni_res == 1
                      else f"scade il {data_lunga(scad)} ({giorni_res} giorni)")
            out.append(f"{urgenza} *{comune}* — {quando}")
            out.append(f"   {pulisci(titolo)}")
            # MAI troncare l'URL: un link tagliato non e' un link, e la provenance
            # e' l'unica cosa che rende difendibile un'estrazione automatica.
            out.append(f"   Atto: {url}")
            out.append("")

    # DISTINCT: un comune ha piu' fonti (novita + albo + atti). Contarle come
    # comuni dava "243 comuni molisani" — piu' del doppio di quanti ne esistono.
    # Un numero sbagliato in fondo al messaggio distrugge tutto cio' che sta sopra.
    tot_com = cx.execute("""SELECT count(DISTINCT comune_istat) FROM fonte
                            WHERE attiva=1 AND ultimo_esito IN ('ok','vuoto')""").fetchone()[0]
    # Il messaggio viaggia da solo: viene inoltrato senza il post fissato, quindi
    # chi lo riceve di terza mano non vede il disclaimer completo. Le due righe
    # che devono esserci SEMPRE sono "non ufficiale" e "verifica sull'atto".
    out.append("—")
    out.append(f"Servizio indipendente, NON ufficiale. Non è gestito né approvato "
               f"da alcun Comune o dalla Regione Molise.")
    out.append(f"Scadenze raccolte automaticamente dai siti e dagli albi pretori di "
               f"{tot_com} comuni molisani, con software a regole (non IA).")
    out.append("Date e contenuti possono essere imprecisi o incompleti: fa fede "
               "l'atto originale del Comune, che trovi nel link di ogni voce. "
               "Verificalo prima di presentare una domanda.")
    out.append("L'assenza di un avviso qui non significa che non esista.")
    out.append("Info e segnalazioni: daniel.molisnt@hotmail.com")
    testo = "\n".join(out)

    nome = "messaggio_mirato.txt" if filtro else "messaggio_settimanale.txt"
    (RADICE / "data" / nome).write_text(testo)
    print(testo)
    print(f"\n[{len(righe)} voci — salvato in data/messaggio_settimanale.txt]")


if __name__ == "__main__":
    main()
