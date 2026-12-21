# Pacchi in TV

Grafica TV a pacchi comandata dal telefono.

- Apri l'indirizzo del servizio sulla TV e scegli "Schermo TV".
- Apri lo stesso indirizzo sul telefono e scegli "Telecomando".

## Pubblicare su Render

1. Metti questa cartella in un repository GitHub.
2. Su Render: New > Blueprint (usa `render.yaml`) oppure New > Web Service con
   start command `node server.js`.

Nessuna dipendenza da installare. La partita è tenuta in memoria dal server:
se il servizio si riavvia, la partita ricomincia. Chiunque abbia l'indirizzo
può usare il telecomando.
