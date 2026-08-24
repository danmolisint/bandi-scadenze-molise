#!/bin/bash
# Ciclo quotidiano. Idempotente: se non cambia niente, non succede niente.
set -u
cd "$(dirname "$0")/.." || exit 1
LOG="data/giornaliero.log"
{
  echo "=== $(date '+%Y-%m-%d %H:%M') ==="
  python3 -u pipeline/ingest.py --tutti          # nuovi documenti
  python3 -u pipeline/collega_atti.py --giorni 30 # atti recenti -> bandi
  python3 -u pipeline/recupera.py --limite 150    # apre cio' che e' rimasto chiuso
  python3 -u pipeline/messaggio.py --giorni 60    # rigenera il messaggio
  python3 -u pipeline/sito.py --giorni 90         # rigenera la pagina pubblica
  [ "$(date +%u)" = "1" ] && python3 -u pipeline/invia_email.py   # lunedi': email con il testo pronto
  echo "=== fine $(date '+%H:%M') ==="
} >> "$LOG" 2>&1
