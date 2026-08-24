#!/usr/bin/env python3
"""
Spedisce il messaggio settimanale gia' pronto, via email.

Perche' non pubblica da solo: i canali WhatsApp non hanno API, e le librerie
non ufficiali rischiano il ban permanente del numero. Ma il problema vero non
e' il copia-incolla — e' ricordarsene. Quindi si automatizza la PREPARAZIONE e
resta manuale la PUBBLICAZIONE, che e' anche l'ultima occasione per rileggere
prima che un errore arrivi a una famiglia.

Configurazione: `.secrets/email.env` (mai nel repo) oppure variabili d'ambiente.

    SMTP_HOST=smtp-relay.brevo.com
    SMTP_PORT=587
    SMTP_USER=...
    SMTP_PASS=...
    EMAIL_DA=daniel.molisnt@hotmail.com
    EMAIL_A=daniel.molisnt@hotmail.com

Uso:
    python3 pipeline/invia_email.py            # invia se c'e' qualcosa
    python3 pipeline/invia_email.py --prova    # stampa e basta, non spedisce
"""
import os, ssl, sys, smtplib, sqlite3, pathlib, datetime
from email.message import EmailMessage

RADICE = pathlib.Path(__file__).resolve().parent.parent
CONF = RADICE / ".secrets" / "email.env"


def configurazione():
    c = {}
    if CONF.exists():
        for riga in CONF.read_text().splitlines():
            riga = riga.strip()
            if riga and not riga.startswith("#") and "=" in riga:
                k, v = riga.split("=", 1)
                c[k.strip()] = v.strip()
    for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "EMAIL_DA", "EMAIL_A"):
        if os.environ.get(k):
            c[k] = os.environ[k]           # l'ambiente vince sul file
    mancanti = [k for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "EMAIL_A") if not c.get(k)]
    return c, mancanti


def contesto():
    """Cosa mettere nell'email oltre al messaggio: urgenze e guasti."""
    cx = sqlite3.connect(RADICE / "data" / "molise.db")
    q = lambda s: cx.execute(s).fetchall()
    aperti = q("SELECT count(*) FROM bandi_aperti")[0][0]
    urgenti = q("""SELECT comune, scadenza, substr(titolo,1,60) FROM bandi_aperti
                   WHERE scadenza <= date('now','+7 day') ORDER BY scadenza""")
    coda = q("""SELECT c.nome, f.valore_data, substr(f.contesto,1,70)
                FROM fatto f JOIN documento d ON d.id=f.documento_id
                JOIN comune c ON c.istat=d.comune_istat
                WHERE f.stato='da_rivedere' AND f.tipo='scadenza'
                  AND f.valore_data BETWEEN date('now') AND date('now','+21 day')
                ORDER BY f.valore_data""")
    rotte = q("""SELECT c.nome, f.adattatore FROM fonte f
                 JOIN comune c ON c.istat=f.comune_istat
                 WHERE f.ultimo_esito='errore' ORDER BY c.nome""")
    return aperti, urgenti, coda, rotte


def corpo():
    msg = (RADICE / "data" / "messaggio_settimanale.txt")
    testo = msg.read_text() if msg.exists() else "(messaggio non generato)"
    aperti, urgenti, coda, rotte = contesto()
    o = []
    o.append("Ecco il messaggio della settimana, pronto da copiare nel canale.")
    o.append("Rileggilo prima di pubblicare: è l'ultimo controllo umano.\n")
    o.append("=" * 60)
    o.append("DA COPIARE")
    o.append("=" * 60 + "\n")
    o.append(testo)
    o.append("\n" + "=" * 60)
    o.append("PROMEMORIA (non copiare)")
    o.append("=" * 60 + "\n")
    o.append(f"Scadenze aperte in totale: {aperti}")
    if urgenti:
        o.append(f"\nEntro 7 giorni ({len(urgenti)}):")
        for c, s, t in urgenti:
            o.append(f"  {s}  {c} — {t}")
    if coda:
        o.append(f"\nDa rivedere a mano, scadono entro 3 settimane ({len(coda)}):")
        for c, s, t in coda:
            o.append(f"  {s}  {c} — …{t}")
        o.append("  (sono estrazioni incerte: il classificatore non se l'è sentita)")
    if rotte:
        o.append(f"\n⚠️ Fonti in errore ({len(rotte)}):")
        for c, a in rotte:
            o.append(f"  {c} ({a})")
    else:
        o.append("\nNessuna fonte in errore.")
    return "\n".join(o)


def main():
    prova = "--prova" in sys.argv
    testo = corpo()
    if prova:
        print(testo); return
    c, mancanti = configurazione()
    if mancanti:
        print(f"email non configurata, mancano: {', '.join(mancanti)}")
        print(f"crea {CONF} — vedi le istruzioni in cima a questo file")
        return
    m = EmailMessage()
    oggi = datetime.date.today()
    m["Subject"] = f"Scadenze Molise — messaggio del {oggi:%d/%m}"
    m["From"] = c.get("EMAIL_DA") or c["SMTP_USER"]
    m["To"] = c["EMAIL_A"]
    m.set_content(testo)
    ctx = ssl.create_default_context()
    with smtplib.SMTP(c["SMTP_HOST"], int(c.get("SMTP_PORT", 587)), timeout=30) as s:
        s.starttls(context=ctx)
        s.login(c["SMTP_USER"], c["SMTP_PASS"])
        s.send_message(m)
    print(f"inviata a {c['EMAIL_A']}")


if __name__ == "__main__":
    main()
