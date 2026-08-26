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
  # il lunedì, il testo pronto per il canale
  if [ "$(date +%u)" = "1" ]; then
    "$PY" -u pipeline/invia_email.py || echo "[email non configurata: il testo è in data/messaggio_settimanale.txt]"
  fi
  echo "=========== fine $(date '+%H:%M') ==========="
} >> "$LOG" 2>&1

# Il log non deve crescere all'infinito
tail -n 4000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
