# Pacchi in TV

Grafica TV a pacchi comandata dal telefono.

- Apri l'indirizzo del servizio sulla TV e scegli "Schermo TV".
- Apri lo stesso indirizzo sul telefono e scegli "Telecomando".
- Si collegano una sola TV e un solo telecomando. Per cambiare dispositivo:
  "Scollega telecomando" sulla TV oppure "Scollega la TV" sul telefono.
  Un posto si libera anche da solo dopo 20 minuti senza collegamento
  (variabile `IDLE_MINUTES`).

Suoni: già pronti in `public/sounds` (allegri per i valori blu, tristi per i rossi,
più telefono del banco, rifiuto, accettazione, cambio, finale e musica di sottofondo).
Si rigenerano con `python3 tools/sounds.py` (serve la cartella FluidR3_GM di
https://github.com/gleitz/midi-js-soundfonts, indicata con `SF_DIR`).

Crediti: campioni FluidR3 GM di Frank Wen, licenza Creative Commons Attribution 3.0
(https://creativecommons.org/licenses/by/3.0/).

La pagina `public/index.html` (e lo sfondo `public/bg.jpg`) si genera con `python3 tools/build.py`
da `tools/page.tpl.html`.

La partita è tenuta in memoria dal server: se il servizio si riavvia,
la partita e i collegamenti ricominciano da zero.
