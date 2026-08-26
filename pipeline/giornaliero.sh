#!/bin/bash
# Ciclo quotidiano. Idempotente: se non è cambiato niente, non succede niente.
#
# Gira sul Mac e non su GitHub Actions per una ragione misurata: i siti dei
# comuni rispondono diversamente a un IP di datacenter. Su 8 comuni di prova,
# 8 riusciti da qui e 0 da Actions. Serve un IP residenziale.
set -u
cd "$(dirname "$0")/.." || exit 1
LOG="data/giornaliero.log"
PY=$(command -v python3)

{
  echo "=========== $(date '+%Y-%m-%d %H:%M') ==========="
  # Tetti di tempo: quel che non finisce oggi riprende domani, invece di
  # bloccare tutto il ciclo.
  # NB: macOS non ha `timeout` (è GNU coreutils). Serve una funzione propria.
  con_tetto() {
    local minuti=$1; shift
    set +m                     # senza questo bash annuncia "Terminated: 15"
    "$@" & local pid=$!        # quando chiude il guardiano: sembra un guasto
    ( sleep $((minuti*60)); kill -TERM $pid 2>/dev/null ) & local guardia=$!
    wait $pid 2>/dev/null; local esito=$?
    kill -TERM $guardia 2>/dev/null
    wait $guardia 2>/dev/null
    return $esito
  }

  con_tetto 90 "$PY" -u pipeline/ingest.py --tutti           || echo "[ingest: interrotto o in errore]"
  con_tetto 90 "$PY" -u pipeline/collega_atti.py --giorni 45 || echo "[collegamento: interrotto o in errore]"
  con_tetto 30 "$PY" -u pipeline/recupera.py --limite 200    || echo "[recupero: interrotto o in errore]"
  "$PY" -u pipeline/messaggio.py --giorni 75
  "$PY" -u pipeline/sito.py --giorni 90
  # Il lunedì, il testo pronto per il canale.
  # Recapito via issue GitHub: non serve SMTP, e GitHub notifica per email da
  # solo. Sta QUI e non in Actions perché la pianificazione di Actions è
  # disattivata (i comuni bloccano gli IP di datacenter): metterlo là
  # significherebbe non riceverlo mai.
  if [ "$(date +%u)" = "1" ]; then
    GH=~/bin/gh
    # il token è quello dell'account del progetto, non dipende da `gh auth switch`
    TOKEN=$("$GH" auth token --user danmolisint 2>/dev/null)
    if [ -n "$TOKEN" ] && [ -s data/messaggio_settimanale.txt ]; then
      VOCI=$(grep -c '^[🔴🟠🟢]' data/messaggio_settimanale.txt || echo 0)
      {
        echo "Messaggio pronto da copiare nel canale."
        echo "Rileggilo prima di pubblicare: è l'ultimo controllo umano."
        echo
        echo '```'
        cat data/messaggio_settimanale.txt
        echo '```'
        echo
        echo "---"
        echo "Chiudi questa issue dopo aver pubblicato."
      } > /tmp/molise-issue.md
      GH_TOKEN="$TOKEN" "$GH" issue create \
        --repo danmolisint/bandi-scadenze-molise \
        --title "Scadenze Molise — $(date +%d/%m), $VOCI voci" \
        --body-file /tmp/molise-issue.md \
        --label messaggio \
        && echo "[issue creata: GitHub ti manda la notifica]"
      rm -f /tmp/molise-issue.md
    else
      echo "[issue non creata: token o messaggio assenti]"
    fi
    # se un giorno configuri SMTP, arriva anche l'email
    "$PY" -u pipeline/invia_email.py 2>/dev/null || true

    # Rete di sicurezza che non dipende da nessuna email: una notifica sul Mac.
    # Se GitHub cambia le impostazioni, se la posta finisce nello spam, se
    # Brevo non è configurato — questa arriva comunque.
    VOCI=$(grep -c '^[🔴🟠🟢]' data/messaggio_settimanale.txt 2>/dev/null || echo 0)
    URGENTI=$(grep -c 'scade OGGI\|scade DOMANI' data/messaggio_settimanale.txt 2>/dev/null || echo 0)
    /usr/bin/osascript -e "display notification \"$VOCI scadenze pronte, $URGENTI urgenti. Il testo è nella issue su GitHub.\" with title \"Bandi e scadenze Molise\" subtitle \"Messaggio del lunedì\" sound name \"Glass\"" 2>/dev/null || true
  fi
  echo "=========== fine $(date '+%H:%M') ==========="
} >> "$LOG" 2>&1

# Il log non deve crescere all'infinito
tail -n 4000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
