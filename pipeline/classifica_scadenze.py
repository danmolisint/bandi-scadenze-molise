#!/usr/bin/env python3
"""
Classificatore delle scadenze: *termine per presentare* oppure *altro*?

Nasce da una misura, non da un'intuizione: le regole generiche ("una data vicino
a una parola-spia") avevano **9% di precisione**, perche' negli atti
amministrativi "scadenza" si riferisce quasi sempre ad altro — validita' di un
DURC, fine lavori, durata di una borsa, un avviso pagoPA.

Due segnali che le regole vecchie non usavano, e che valgono molto:

  * **L'ORA.** «entro le ore 13:00 del giorno 20.08.2026» — i termini di
    presentazione hanno un orario; le scadenze di validita' quasi mai.
  * **«pena l'esclusione»** e il lessico del protocollo: appaiono solo dove
    qualcuno deve consegnare qualcosa.

Punteggio, non booleano: serve a produrre una CONFIDENZA che alimenti il review
gate gia' esistente, invece di una risposta secca che nasconde l'incertezza.
"""
import re

# --- ciò che indica un vero termine di presentazione
POSITIVI = [
    (r"pena\s+(?:l['’]|di\s+)esclusion", 4, "pena l'esclusione"),
    (r"entro\s+le\s+ore\s+\d{1,2}[:.]\d{2}", 4, "termine con orario"),
    (r"ore\s+\d{1,2}[:.]\d{2}\s+del\s+(?:giorno\s+)?\d", 4, "orario + giorno"),
    (r"protocollo\s+(?:generale|dell['’]ente)", 3, "consegna al protocollo"),
    (r"(?:far\s+)?pervenire\s+(?:entro|improrogabilmente)", 3, "pervenire entro"),
    (r"domand[ae]\s+di\s+(?:partecipazione|ammissione|contributo)", 3, "domanda di partecipazione"),
    (r"termine\s+perentorio", 3, "termine perentorio"),
    (r"invio\s+telematico", 2, "invio telematico"),
    (r"present\w+\s+(?:la\s+)?(?:domanda|istanza|offerta|candidatura)", 2, "presentare domanda"),
    (r"busta\s+(?:chiusa|sigillata)", 2, "busta chiusa"),
    (r"proposta\s+progettuale", 1, "proposta progettuale"),
    (r"\bistanz[ae]\b", 1, "istanza"),
    # forme viste sui comuni Municipium, dove i bandi vivono come news
    (r"domanda\s+(?:pu[oò]|potr[aà]|deve)\s+essere\s+present", 4, "domanda presentabile"),
    (r"avviso\s+pubblico\s+per\s+l", 2, "avviso pubblico per"),
    (r"aventi\s+diritto", 2, "aventi diritto"),
    (r"\bbonus\b|contributo\s+(?:economico|straordinario)", 2, "misura di sostegno"),
    # Forme trovate sugli avvisi scolastici dei comuni: dicono chiaramente
    # "presentare una domanda" senza usare l'orario ne' "pena l'esclusione",
    # quindi le regole precedenti le lasciavano tutte in coda.
    (r"termine\s+(?:ultimo\s+)?(?:per|di\s+scadenza\s+per)\s+la\s+present", 4, "termine per la presentazione"),
    (r"domand[ae][^.]{0,40}(?:dovranno|devono|potranno)\s+essere\s+(?:present|trasmess|inoltrat|consegn)", 4, "domande da presentare"),
    (r"domand[ae]\s+di\s+(?:iscrizione|ammissione)", 3, "domanda di iscrizione"),
    (r"(?:potranno|possono)\s+present\w+\s+(?:la\s+)?(?:domanda|istanza|richiesta)", 3, "possono presentare domanda"),
    (r"iscrizion[ei]\s+al\s+servizio", 2, "iscrizione al servizio"),
    (r"present\w+\s+entro\s+(?:e\s+non\s+oltre\s+)?il", 3, "presentare entro il"),
]

# --- CHI deve presentare? Un termine può essere autentico e riguardare il
# COMUNE, non il cittadino: la delibera con cui l'ente si candida a un bando
# ministeriale ha un termine perentorio e un orario, quindi supera ogni prova
# formale — ma pubblicarla in un canale per famiglie è rumore che erode fiducia.
DESTINATARIO_ENTE = [
    (r"portale\s+bandi\s+della\s+direzione\s+generale", 5, "candidatura dell'ente al ministero"),
    (r"(?:approvazione\s+della\s+)?candidatura\s+del\s+progetto", 4, "candidatura di progetto"),
    (r"quest[ao]\s+amministrazione\s+(?:intende|partecipa|si\s+candida)", 4, "è l'ente a partecipare"),
    (r"il\s+comune\s+(?:di\s+\w+\s+)?(?:intende\s+)?(?:partecipar|candidar)", 4, "è il comune a candidarsi"),
    (r"deliberazione\s+di\s+giunta.{0,60}candidatur", 3, "delibera di candidatura"),
    (r"quadro\s+economico\s+e\s+dell.{0,3}impegno", 3, "atto interno di progetto"),
]

# --- ciò che indica tutt'altro
NEGATIVI = [
    (r"\bd\.?u\.?r\.?c\.?\b|INPS_|INAIL_", 5, "DURC"),
    (r"scadenz[ae]\s+validit", 5, "validità documento"),
    (r"pagopa|avviso\s+di\s+pagamento", 5, "avviso di pagamento"),
    (r"borsa\s+lavoro", 4, "borsa lavoro"),
    (r"fine\s+lavori|ultimazione\s+(?:dei\s+)?lavori", 4, "fine lavori"),
    (r"da\s+concludersi\s+entro|concluder\w+\s+entro", 4, "conclusione progetto"),
    (r"rendicontazion", 3, "rendicontazione"),
    (r"proroga\s+(?:della\s+)?scadenz", 3, "proroga"),
    (r"periodo\s+di\s+\w+\s+mesi", 3, "durata contratto"),
    (r"realizzare\s+il\s+progetto.{0,40}entro", 3, "esecuzione progetto"),
    (r"polizza|fideiuss|garanzi[ae]", 3, "garanzia"),
    (r"gazzetta\s+ufficiale", 2, "riferimento normativo"),
    (r"validit[aà]\s+(?:del|della)", 2, "validità"),
    # rumore trovato allargando: date che NON sono termini
    (r"white\s?list", 5, "iscrizione whitelist"),
    (r"iscrizione\s+(?:in\s+data|whitelist)", 4, "data di iscrizione"),
    (r"aliquot[ae]", 4, "aliquote tributarie"),
    (r"\bacconto\b.{0,30}\bsaldo\b|scadenze\s+di\s+pagamento", 3, "rate di pagamento"),
    (r"data\s+richiesta", 3, "data richiesta documento"),
]


def classifica(contesto):
    """Ritorna (esito, confidenza, motivi).

    esito ∈ {presentazione, altro, incerto}
    La confidenza e' pensata per il gate: >=0.80 pubblica, sotto va in coda.
    """
    t = (contesto or "").lower()
    punti, motivi = 0, []
    for rx, peso, nome in POSITIVI:
        if re.search(rx, t, re.I):
            punti += peso; motivi.append("+" + nome)
    for rx, peso, nome in NEGATIVI:
        if re.search(rx, t, re.I):
            punti -= peso; motivi.append("−" + nome)
    # Il destinatario pesa quanto la natura del termine: un termine vero ma
    # rivolto all'ente non appartiene a un canale per cittadini.
    for rx, peso, nome in DESTINATARIO_ENTE:
        if re.search(rx, t, re.I):
            punti -= peso; motivi.append("⊘" + nome)

    if punti >= 4:
        return "presentazione", min(0.95, 0.70 + 0.05 * punti), motivi
    if punti >= 2:
        return "presentazione", 0.65, motivi
    if punti <= -4:
        return "altro", min(0.95, 0.70 + 0.05 * abs(punti)), motivi
    if punti <= -2:
        return "altro", 0.65, motivi
    return "incerto", 0.45, motivi


if __name__ == "__main__":
    import sqlite3, pathlib, sys
    R = pathlib.Path(__file__).resolve().parent.parent
    cx = sqlite3.connect(R / "data" / "molise.db")
    solo_future = "--future" in sys.argv
    q = """SELECT f.id, f.valore_data, f.contesto, c.nome
           FROM fatto f JOIN documento d ON d.id=f.documento_id
           JOIN comune c ON c.istat=d.comune_istat
           WHERE f.tipo='scadenza' AND f.contesto IS NOT NULL"""
    if solo_future:
        q += " AND f.valore_data >= date('now')"
    q += " ORDER BY f.valore_data"
    righe = cx.execute(q).fetchall()

    from collections import Counter
    conta = Counter()
    print(f"{len(righe)} scadenze\n" + "=" * 78)
    for fid, data, ctx, comune in righe:
        esito, conf, motivi = classifica(ctx)
        conta[esito] += 1
        if esito == "presentazione" or solo_future:
            simbolo = {"presentazione": "✓", "altro": "·", "incerto": "?"}[esito]
            print(f"{simbolo} [{data}] {comune:<18} {esito:<14} conf {conf:.2f}")
            print(f"    {', '.join(motivi[:4]) if motivi else 'nessun segnale'}")
            print("    " + re.sub(r"\s+", " ", ctx)[:104])
    print("\n" + "=" * 78)
    for k, v in conta.most_common():
        print(f"   {k:<16} {v:>3}  ({100*v/len(righe):.0f}%)")
