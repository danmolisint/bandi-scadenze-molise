# Prompt per ChatGPT — logo del canale

> ⚠️ **Chiedi codice SVG, non un'immagine.** I generatori di immagini producono
> loghi sfocati, asimmetrici e con geometrie sbagliate. Un logo è geometria
> esatta: l'SVG è deterministico, si scala all'infinito e lo puoi correggere.
> Se ti propone di generare un'immagine, insisti sull'SVG.

---

## Prompt da copiare

Sei un designer di identità visive. Devi disegnare il marchio per un canale
informativo, e mi serve **codice SVG**, non un'immagine generata.

**IL PROGETTO**
Si chiama "Bandi e scadenze Molise". È un canale WhatsApp indipendente e non
ufficiale che raccoglie dagli albi pretori e dai siti dei 136 comuni del Molise
i bandi, gli avvisi e i contributi con scadenza aperta — trasporto scolastico,
borse di studio, rimborsi, sostegno alle famiglie — e li segnala ai cittadini
prima che scadano. Gestito da una persona sola, gratis, senza pubblicità.

**IL CONCETTO DA REALIZZARE**
Un punto esclamativo dove il punto in basso NON è un cerchio, ma la sagoma
geografica della regione Molise. Il segno universale di avviso diventa specifico
di un luogo. Sopra: una barra verticale a estremità arrotondate. Sotto, al posto
del punto: la sagoma del Molise. Il tutto centrato su un disco pieno.

**LA SAGOMA DEL MOLISE — usa ESATTAMENTE questo tracciato**
Non inventarla e non approssimarla: è il confine amministrativo reale,
normalizzato in un viewBox 0 0 100 100.

```
M39.19,80.94 L38.63,80.27 L37.68,80.72 L32.87,78.86 L31.64,78.93 L28.13,76.89 L28.77,76.42 L27.70,75.32 L25.27,75.52 L24.56,74.13 L18.96,73.91 L18.35,76.15 L17.26,75.73 L14.88,73.02 L14.00,75.04 L11.59,77.62 L11.95,78.25 L11.25,79.63 L13.45,82.25 L13.35,84.18 L14.15,86.04 L11.67,84.78 L8.31,85.59 L7.01,82.97 L4.89,81.40 L5.41,79.11 L3.02,77.94 L4.24,75.79 L2.60,74.55 L4.40,72.41 L7.09,71.28 L5.26,69.57 L6.53,69.18 L6.96,67.75 L4.74,65.61 L5.74,62.00 L4.56,60.20 L3.75,56.66 L0.00,53.20 L1.19,52.37 L3.45,52.45 L6.37,53.84 L7.45,51.65 L9.20,51.69 L9.18,49.79 L10.53,47.79 L12.57,47.71 L13.62,51.07 L14.93,49.02 L14.29,47.99 L14.72,46.92 L17.90,46.63 L18.91,44.66 L19.48,46.48 L20.74,46.47 L21.32,44.47 L18.88,43.27 L18.33,40.11 L16.89,37.91 L18.45,36.25 L21.00,36.20 L20.93,35.57 L22.75,34.61 L23.40,32.70 L28.12,28.75 L29.74,30.65 L31.37,30.34 L32.94,34.04 L34.21,34.25 L34.44,32.72 L35.70,32.13 L35.88,33.67 L37.40,33.25 L40.37,36.35 L41.08,36.38 L42.89,43.43 L42.10,44.92 L44.94,45.19 L45.69,43.95 L48.26,42.18 L48.34,40.83 L49.88,39.22 L51.37,38.91 L53.81,35.30 L55.16,31.12 L59.22,28.14 L59.62,24.81 L64.16,18.90 L68.79,15.65 L68.93,15.10 L67.29,14.06 L68.67,11.25 L77.94,16.37 L87.16,18.24 L87.49,18.64 L86.70,18.37 L87.06,19.85 L89.00,21.03 L93.29,25.29 L98.04,26.84 L97.56,29.55 L98.29,32.22 L97.40,32.81 L96.50,34.97 L95.45,35.47 L95.04,36.79 L96.31,39.31 L96.35,40.99 L96.16,42.09 L95.16,42.83 L94.85,44.72 L96.32,46.50 L95.23,46.50 L95.12,47.18 L96.67,49.60 L100.00,50.85 L96.36,52.56 L95.46,53.46 L95.16,54.94 L94.14,53.87 L94.14,54.95 L90.88,56.56 L90.47,58.80 L88.90,59.06 L88.89,60.37 L87.43,60.39 L85.84,58.70 L83.82,58.09 L83.12,58.21 L81.37,60.72 L82.38,61.76 L82.63,63.75 L81.62,70.81 L84.01,71.74 L87.39,75.32 L85.92,76.03 L85.31,77.22 L82.42,78.64 L77.39,79.87 L75.64,81.91 L73.91,81.88 L70.87,79.58 L69.15,79.08 L68.03,80.21 L67.49,82.89 L66.13,83.87 L63.55,84.71 L62.16,83.61 L59.41,84.08 L59.05,85.49 L58.34,85.06 L57.55,85.45 L54.24,88.75 L51.23,85.66 L50.00,87.05 L47.73,86.41 L46.22,86.72 L44.87,85.82 L43.94,82.72 L39.19,80.94 Z
```

**COLORI**
- Verde bosco `#1b3a2f`
- Avorio `#f2ede4`
Due versioni: verde su avorio e avorio su verde. Nessun altro colore, nessun
gradiente, nessuna ombra.

**VINCOLI TECNICI, NON NEGOZIABILI**
1. Deve restare leggibile a **40×40 pixel**: è la dimensione reale nella lista
   dei canali WhatsApp. Verifica mentalmente a quella scala.
2. Verrà **ritagliato a cerchio**: nessun elemento importante entro il 6% dal
   bordo, e il disco deve riempire tutto il quadrato.
3. Massimo **due forme leggibili**. A quella dimensione tre elementi diventano
   una macchia.
4. Nessun testo dentro il marchio.
5. `viewBox="0 0 1024 1024"`, forme in path puri, nessun font, nessun raster
   incorporato, nessuna dipendenza esterna.

**COSA NON FARE — sono errori già verificati su questo progetto**
- Niente font serif ad alto contrasto: i tratti sottili spariscono a 40px.
- Niente fumetto/nuvoletta: dentro WhatsApp è la forma meno distintiva possibile,
  è l'icona dell'app stessa.
- Niente stemma o bandiera della Regione Molise: il servizio è esplicitamente
  NON ufficiale, e lo stemma è approvato con legge regionale.
- Niente marchio "diviso a metà" fra lettera e cartina: mezza M non si riconosce
  e mezzo Molise nemmeno.
- Niente archi, cornici o anelli decorativi che tocchino il bordo: il ritaglio
  circolare li taglia.

**COSA CONSEGNARE**
1. Il codice SVG completo delle due versioni cromatiche.
2. Una nota di due righe su come si comporta a 40px.
3. Una variante alternativa a tua scelta, se pensi ce ne sia una più forte —
   ma motivata, non decorativa.

---

## Se vuoi provare gli altri due concetti

Sostituisci il blocco **IL CONCETTO DA REALIZZARE** con uno di questi, lasciando
tutto il resto invariato.

**Monogramma scavato**
> Una lettera "M" maiuscola piena, a tratti spessi e terminali netti (stile
> punzone, non font da tastiera), con la sagoma del Molise **sottratta** dal suo
> corpo: il territorio è il vuoto dentro la lettera. La M resta interamente
> leggibile.

**Banda araldica**
> Un disco attraversato da una banda diagonale che scende da sinistra in alto a
> destra in basso (in araldica è la "banda"; se sale è una "sbarra", ed è
> sbagliata). Richiama lo stemma molisano — scudo rosso con banda d'argento — ma
> nei colori indicati sopra, non in rosso e argento. Facoltativa: una stella a
> cinque punte nel campo in alto a destra.
