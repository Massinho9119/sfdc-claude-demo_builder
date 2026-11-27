# Acme Financial — Wealth Advisor · La storia da raccontare

> Numeri verificati in Data Cloud e sulla dashboard il 16/10/2026. I dati si spostano con la data della
> build (l'ultimo mese è sempre quello corrente) e la dashboard parte dall'inizio dell'anno: i valori
> "da inizio anno" cambiano con il mese della build, quelli puntuali restano simili. Arrotonda pure.

## In una frase
**Allerta precoce sulla perdita dei clienti di valore**: il segmento più redditizio sta portando
il patrimonio altrove, e nei report tradizionali nessuno se n'è accorto.

## Il cliente e la persona
Acme Financial è una società di wealth management con 12 consulenti e 150 clienti in tre segmenti:
Mass Affluent (< 1 M$), High Net Worth (1–5 M$), Ultra High Net Worth (> 5 M$).
Protagonista: **Sarah Mitchell**, Wealth Advisor (il "Welcome" della dashboard), che deve capire
*quali* clienti sta perdendo *prima* che chiudano il conto, e agire subito.

## La storia
> "Negli ultimi sei mesi qualcosa si è rotto nel segmento più redditizio. Gli High Net Worth stanno
> spostando patrimonio altrove: prima calano i nuovi apporti, poi la quota di portafoglio, infine se ne vanno.
> Il patrimonio totale tiene, perché gli Ultra High Net Worth crescono, quindi nei report nessuno se n'è accorto."

| Segnale | Prima | Oggi |
|---|---|---|
| AUM totale | ~582 M$ un anno fa | **~495 M$ (−15% anno su anno)** |
| AUM segmento High Net Worth | ~176 M$ sei mesi fa | **~131 M$ (−26%)** |
| Net New Assets al mese | ~9 M$ | **~3–4 M$**; da inizio anno 68,5 M$ = **71% del goal di 96 M$** |
| Churn mensile High Net Worth | ~1,5% | **~4–5% negli ultimi mesi, 7% nell'ultimo** |
| Churn medio da inizio anno | goal ≤ 2% | **2,67%** (High Net Worth 3,3%) |
| Wallet share media | ~42% (goal) | **39,3% da inizio anno, 36,8% nell'ultimo mese** |
| AUM Mass Affluent e Ultra High Net Worth | stabile | stabile o in crescita |

## La dashboard
Header con logo, titolo e "Welcome, Sarah Mitchell" · filtri (periodo, Client Tier, Advisor, Client) ·
4 metriche con trendline e goal · 3 grafici interattivi · tabella operativa dei clienti con link al CRM
e pulsante **Create Follow-up Task**.

## Percorso (circa 10 minuti)
1. **Le 4 metriche in alto.** *"A colpo d'occhio: il patrimonio tiene… ma guardate i goal."*
   Net New Assets è al 71% dell'obiettivo con 3 mesi da fare, churn e wallet share sono fuori target.
2. **AUM Trend:** la curva scende negli ultimi mesi. *"Il patrimonio gestito si sta erodendo."*
3. **Churn Rate by Segment:** gli High Net Worth spiccano. **Clicca la barra High Net Worth**: tutta la
   dashboard si filtra. *"Il problema è concentrato nel segmento più redditizio."*
4. **AUM by Region:** clicca una fetta per vedere una regione. *"Dove sta il patrimonio a rischio?"*
5. **Client Action List:** i clienti del segmento filtrato. *"Ecco chi chiamare domani."*
   Clicca il **nome di un cliente** → si apre il record nel CRM. Torna, seleziona una riga e premi
   **Create Follow-up Task** → il task viene creato sul cliente senza lasciare la dashboard.
6. **Concierge:** *"Ora vediamo cosa succede quando il consulente fa semplicemente una domanda."*
   - "Which advisors have the highest churn rate this quarter?" → chi deve intervenire.
   - "Which clients have declining wallet share?" → la lista dei clienti da chiamare.
   - **Bonus:** "Which advisors are underperforming in retention?" → Concierge chiede come definire
     "underperforming", lo spieghi a parole e crea il calcolo al volo.

## Il messaggio di valore
- **Da reattivo a proattivo:** il segnale si vede mesi prima della chiusura del conto, e i goal dicono
  subito se si è fuori rotta.
- **Dall'insight all'azione in un clic:** dal grafico al cliente, dal cliente al task nel CRM.
- **Self-service per chi non è analista:** domande in linguaggio naturale, nessun report da aspettare.
- **Una sola verità:** "churn" e "AUM" sono definiti nel semantic model, uguali per tutti e per l'AI.
- **Il ritorno:** ~45 M$ di AUM High Net Worth in fuga in sei mesi. Trattenerne anche una parte ripaga la piattaforma.

## Attenzione
- Anche il churn degli **Ultra High Net Worth** è salito (rumore: pochi clienti). Non dire "gli altri
  segmenti sono stabili"; di' "**il patrimonio** degli altri segmenti è stabile".
- I goal valgono sull'anno solare: se cambi il periodo della dashboard (es. ultimi 180 giorni) spariscono
  dai riquadri. Nei riquadri con un goal, il goal prende il posto del confronto con il periodo precedente.
- I clienti si chiamano "Client M1", "Client A2"…: sono dati sintetici, dillo prima che lo noti il cliente.
- Il dato Northeast della wallet share (dal 41,8% al 38,7%) viene dalla build precedente: non ricontrollato.
