# Pacchi in TV

Grafica TV a pacchi comandata dal telefono.

- Apri l'indirizzo del servizio sulla TV e scegli "Schermo TV".
- Apri lo stesso indirizzo sul telefono e scegli "Telecomando".
- Si collegano una sola TV e un solo telecomando. Per cambiare dispositivo:
  "Scollega telecomando" sulla TV oppure "Scollega la TV" sul telefono.
  Un posto si libera anche da solo dopo 20 minuti senza collegamento
  (variabile `IDLE_MINUTES`).

La pagina `public/index.html` si genera con `python3 tools/build.py`
da `tools/page.tpl.html`.

La partita è tenuta in memoria dal server: se il servizio si riavvia,
la partita e i collegamenti ricominciano da zero.
