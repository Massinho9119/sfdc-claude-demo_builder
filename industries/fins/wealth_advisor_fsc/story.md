# Acme Financial — Wealth Advisor (stile FSC) · La storia da raccontare

> I numeri cambiano un po' di mese in mese: arrotonda pure.

## In una frase
**Allerta precoce sulla perdita dei clienti di valore, vista dentro il portafoglio**: gli High Net Worth
chiudono uno dopo l'altro i loro conti e prodotti di investimento e poi se ne vanno, mentre il patrimonio
totale sembra tenere.

## Le parole della demo
Sullo schermo i nomi sono in inglese. Ecco cosa vogliono dire.

| A schermo | Cosa dire |
|---|---|
| **AUM** (Assets Under Management) | il patrimonio dei clienti che gestiamo noi |
| **Net New Assets** | i soldi nuovi entrati meno quelli usciti nel periodo: la raccolta netta |
| **Wallet Share** | quanta parte del patrimonio totale del cliente gestiamo noi (il resto è da altre banche) |
| **Client Churn Rate** | in media, ogni mese, quanti clienti su 100 iniziano ad andarsene |
| **Accounts Closed** | quanti conti e prodotti hanno chiuso i clienti |
| **Mass Affluent · High Net Worth · Ultra High Net Worth** | i tre segmenti di clienti: sotto 1 M$, da 1 a 5 M$, sopra 5 M$ di patrimonio |
| **Churn Risk** (nella scheda cliente) | da 0 a 100, quanto è probabile che il cliente se ne vada |
| **Engagement** (nella scheda cliente) | da 0 a 100, quanto il cliente è attivo e in contatto con noi |
| **Goal Off Track** | un obiettivo finanziario del cliente (pensione, studi dei figli, casa) che sta andando male |
| **Concierge** | l'assistente AI di Tableau Next: risponde a domande scritte in linguaggio normale |

## Il cliente e la persona
Acme Financial è una società di wealth management con 12 consulenti e 150 clienti. I dati seguono il
modello di **Financial Services Cloud**: clienti, conti, posizioni in portafoglio e obiettivi finanziari.

Protagonista: **Sarah Mitchell**, **Head of Wealth Advisory** (è il "Welcome, Sarah Mitchell" in alto nella
dashboard). Guida i 12 consulenti e risponde del patrimonio di tutti i clienti. Deve capire *quali* clienti
stiamo perdendo, *di quale consulente sono*, e intervenire con lui *prima* che chiudano l'ultimo conto.

Le clienti della storia sono due, **intercambiabili**: scegline una per demo. Hanno entrambe foto e scheda
pronta nel CRM.
- **Hannah Reyes**, seguita dal consulente **Marcus Delgado**
- **Hannah Ibarra**, seguita dalla consulente **Vanessa Fischer**

Sarah non è la loro consulente: è la responsabile dei consulenti.

## La storia
> "Negli ultimi sei mesi gli High Net Worth hanno iniziato ad andarsene, un prodotto alla volta. Prima
> chiudono il conto titoli e le gestioni patrimoniali, poi il conto liquidità e i trust, e alla fine resta
> solo la previdenza: è l'ultimo passo prima di perderli. Il patrimonio totale tiene, perché gli Ultra
> High Net Worth compensano, quindi nei report nessuno se n'è accorto."

### I 5 numeri da citare
| | Numero | Dove si vede |
|---|---|---|
| 1 | **Patrimonio totale ~559 M$, solo −4% in un anno**: sembra tutto a posto | riquadro AUM |
| 2 | **Churn High Net Worth 4,4%** contro ~2% degli anni prima: più del doppio | grafico Churn Rate by Segment |
| 3 | **28 conti chiusi** da inizio anno dai soli High Net Worth | riquadro Accounts Closed, con il filtro High Net Worth |
| 4 | **Patrimonio High Net Worth −13% in sei mesi**: ~20 M$ persi | se te lo chiedono, da Concierge |
| 5 | **16 clienti a forte rischio, 39,2 M$ di patrimonio** | Concierge, passo 4 |

## Prima della demo (5 minuti)
- [ ] Apri la dashboard e controlla che si carichi.
- [ ] Apri il pannello **Agentforce** (in alto a destra della dashboard) e, dal menu a tendina accanto al
      nome, scegli **Tableau Next Concierge**. Non usare "Data 360 Data Q&A Agent": dà numeri sbagliati.
- [ ] Fai una volta la domanda del passo 4, così sai cosa aspettarti (ogni risposta richiede circa un minuto).
- [ ] Scegli quale Hannah usare e **cancella i task delle prove precedenti**: durante la demo devi veder
      comparire quello nuovo. Chiedi a Claude *"azzera i task della demo"*, oppure apri la scheda della
      cliente → pannello Activity → freccia accanto al task → Delete.

## Percorso (circa 10 minuti)
Il filo: **segmento → clienti a rischio → una cliente → azione → perché**.

**1. Le metriche in alto.**
*"A colpo d'occhio il patrimonio tiene… ma guardate gli obiettivi e i conti chiusi."*
Indica: Net New Assets sotto l'obiettivo a due mesi dalla fine dell'anno, churn e wallet share fuori target,
conti chiusi in aumento.

**2. AUM Trend.**
*"La curva oscilla ma non crolla: per questo nessuno ha dato l'allarme."*

**3. Churn Rate by Segment.** Clicca la barra **High Net Worth**: tutta la dashboard si filtra.
*"Il problema è concentrato nel segmento più redditizio."*
Indica il riquadro Accounts Closed: 28 conti chiusi da inizio anno solo in questo segmento.
*"Non se ne vanno di colpo: prima chiudono dei conti. È questo il segnale da cogliere."*
(Quali conti chiudono, e in che ordine, lo fai vedere al passo 5 nella scheda della cliente: in dashboard
si vede solo quanti sono.)

**4. Concierge: chi sono, e quanto vale il problema?**
*"Ok, il segmento è questo. Ma chi sono questi clienti?"*
Apri il pannello Agentforce e scrivi:
> Which High Net Worth clients have a churn risk score of 70 or higher? Show their current AUM and
> advisor, and tell me the total assets at risk.

Mentre aspetti (circa un minuto): *"Sarah non sa scrivere query e non ha un analista libero: fa la domanda
come la farebbe a un collega."*
La risposta: **16 clienti, 39,2 M$ di patrimonio a rischio**, con un grafico e la classifica. In testa ci
sono **Hannah Ibarra (97)** e **Hannah Reyes (94)**.
*"In un minuto Sarah sa quanto vale il problema e chi chiamare. Prima ci voleva un analista e una settimana."*
Poi scegli la tua Hannah:
- **Ibarra**: *"Partiamo dalla prima della lista."*
- **Reyes**: *"Partiamo da Hannah Reyes: il suo consulente, Marcus Delgado, ha altri due clienti in questa lista."*

**5. Dalla dashboard all'azione.**
*"Ecco chi chiamare domani."* Nella tabella **Client Action List** (il filtro High Net Worth è ancora
attivo) seleziona **solo la riga** della tua Hannah e premi **Create Follow-up Task**. Compila la finestra
mentre racconti:
- **Subject**: scrivi *Retention call – portfolio review*
- **Due Date**: domani. *"La chiamo domani mattina."*
- **Comments**: *"Coinvolgo subito il suo consulente."* Copia il testo della tua Hannah:
  - Reyes: *Joint call with her advisor Marcus Delgado. Closed Trust and Cash Management in May. Churn risk
    94%, wallet share 35%. Review retirement plan and cash allocation before she moves the last account.*
  - Ibarra: *Joint call with her advisor Vanessa Fischer. Closed Managed Portfolio in July and Trust in
    August. Churn risk 97%, wallet share 35%. Review retirement plan before she moves the last account.*
- Premi il pulsante in basso a destra (compare "Task created for …"), poi **Finish**.

*"Sarah non ha aperto un'altra applicazione e non ha ricopiato niente: l'attività è già nel CRM, con
priorità alta."*

Ora clicca il **nome** della cliente → **Open client in CRM**. Si apre la sua scheda in una nuova finestra:
- a sinistra la **foto** e le barre **Wallet Share, Churn Risk, Engagement**;
- al centro i conti: quelli chiusi e la previdenza ancora aperta;
- a destra, in **Activity**, il task appena creato.

Indica i conti al centro: *"Ecco come se ne vanno: un prodotto alla volta. Hannah ha già chiuso [i conti
chiusi della tabella sotto], le resta solo la previdenza. È l'ultimo passo prima di perderla."*

| | Hannah Reyes | Hannah Ibarra |
|---|---|---|
| Città, livello cliente | Philadelphia, Gold | Columbus, Platinum |
| Consulente | Marcus Delgado | Vanessa Fischer |
| Età | 36 | 48 |
| Patrimonio da noi · patrimonio totale | 2,1 M$ · 6 M$ | 1,9 M$ · 5,3 M$ |
| Wallet Share · Churn Risk · Engagement | 35% · 94 · 19 | 35% · 97 · 23 |
| Conti chiusi | Trust e Cash Management (**maggio**) | Managed Portfolio (**luglio**), Trust (**agosto**) |
| Ancora aperto | solo la previdenza (2,1 M$) | solo la previdenza (1,9 M$) |

*"Dall'insight all'azione, e l'azione è già nel CRM, sul record del cliente."*

**6. Concierge: perché se ne vanno?**
*"Ora che so chi chiamare, voglio capire perché."* Scrivi:
> Why are the High Net Worth clients with a churn risk score of 70 or higher at risk? Compare them with the
> other High Net Worth clients on engagement score, wallet share, closed financial accounts and off-track
> goals, and explain the main drivers.

La risposta, con un grafico di confronto:
- **motivo n. 1, l'engagement è crollato**: i clienti a rischio sono in media a **32**, meno della metà
  degli altri. *"Non li raggiungiamo più, o con la testa se ne sono già andati."*
- **motivo n. 2, i conti chiusi**: **20 quest'anno** solo per questi 16 clienti. *"Stanno smontando la
  relazione."*
- **cosa non c'entra**: la wallet share è uguale nei due gruppi. *"Guardando solo il patrimonio non te ne
  accorgi."*

*"Non è solo un punteggio: Concierge mi spiega il perché con i dati del CRM, e mi dice anche dove non
guardare."* Cita solo i numeri dei clienti a rischio (32 e 20): quelli del gruppo di confronto, nella
risposta, sono approssimati.

**Chiusura (facoltativa).** Scrivi:
> Which advisors are underperforming in retention?

In testa alla classifica: **Marcus Delgado** e **Julia Harper**.
*"Non ho dovuto spiegare cosa vuol dire 'underperforming': ha usato da solo la definizione di churn."*
Se hai scelto Reyes: *"E Marcus Delgado è proprio il consulente di Hannah: so con chi parlare per primo."*

## Se ti chiedono…
- **"Perché i clienti sono sempre 150, se se ne vanno?"** → *"Il churn conta chi inizia ad andarsene, cioè
  chi chiude un prodotto, non chi è già sparito. È il segnale che ci serve vedere in tempo."* (Per questo
  la stessa cliente può contare più volte: Hannah Ibarra tre.) Non dire "abbiamo perso il 2,8% dei clienti".
- **"Il churn High Net Worth è al 4–5% ogni mese?"** → No: cambia molto da un mese all'altro (0% ad aprile,
  18,5% a ottobre). Parla del dato da inizio anno: **4,4% contro ~2% prima**.
- **"Quindi il patrimonio totale crolla?"** → No, cala solo del 4%: *"il totale tiene, ed è proprio per
  questo che nessuno se n'è accorto."*
- **"Gli altri segmenti sono stabili?"** → Di' *"**il patrimonio** degli altri segmenti è stabile"*: anche
  gli Ultra High Net Worth hanno un po' di churn (2,9%), ma sono pochi clienti.
- **"Questi sono i componenti di Financial Services Cloud?"** → I clienti sono veri Person Account
  dell'org; conti, posizioni e obiettivi *imitano* FSC. Non promettere Household o la mappa delle relazioni
  e non aprire Setup.
- **"Perché nella lista Accounts ci sono anche altre aziende?"** → Sono dati dimostrativi dell'org. Apri
  sempre i clienti dalla dashboard, non dall'elenco: dashboard e Concierge vedono solo i 150 clienti della demo.
- **"I consulenti sono utenti Salesforce?"** → No, hanno nomi realistici ma sono solo dati della demo.
- **"Da dove vengono nomi, email e telefoni?"** → Sono inventati (email @example.com, telefoni 555-…).
- **"Perché il consulente di Hannah Reyes è di un'altra regione?"** → Il consulente segue clienti in più
  regioni: la regione del cliente è dove vive lui, non dove lavora il consulente.
- **"Quanti conti Brokerage sono chiusi?"** → Sull'intero storico è metà (53 su 110) e sembra tanto.
  Riporta il discorso agli ultimi sei mesi degli High Net Worth.

## Domande di riserva per Concierge
Ogni risposta richiede circa un minuto. Risposte verificate il 05/11/2026, salvo dove indicato.
- "How many accounts were closed by High Net Worth clients this quarter?" → **12** a novembre. Il numero
  cambia con il mese.
- "Which account types did High Net Worth clients close in the last 6 months?" → nei dati: Brokerage 11,
  Managed Portfolio 7, Cash Management 5, Trust 3, Retirement **0**. *"La previdenza non la chiude nessuno:
  è l'ultimo conto che resta."* **Non ancora provata**: falla prima della demo, prima di usarla davanti al cliente.
- "Show me total market value by asset class." → la prima voce è la liquidità (**Cash 185,5 M$**), poi
  azioni 169,4 M$, obbligazioni 113,4 M$, fondi ed ETF 60,0 M$, investimenti alternativi 30,7 M$.
  *"Un terzo del portafoglio è fermo in liquidità: è il segnale che qualcuno si prepara a uscire."*
- "Which clients have financial goals off track?" → **48 obiettivi su 41 clienti**, il 73% sono High Net
  Worth: la lista per la prossima revisione del piano.
- "What percentage of total market value is held in cash for each client segment?" → **High Net Worth
  40,4%**, contro circa 30% negli altri segmenti. *"Ecco la liquidità parcheggiata."*

**Sulla Hannah scelta.** Scrivi sempre "the client Hannah …": senza "client" Concierge la cerca tra i
consulenti e non la trova.
- "Show me the monthly wallet share and net new assets for the client Hannah Reyes over the last 12
  months." → la wallet share scende dal **45%** a circa **35%** e la raccolta diventa **negativa**;
  Concierge conclude che potrebbe spostare il patrimonio verso un concorrente.
  Con Ibarra (non ancora provata): nei dati stesso andamento, raccolta negativa da luglio.
- "List the financial accounts of the client Hannah Reyes with account type, status, balance and close
  date. What does it tell us?" → i 3 conti, con Trust e Cash Management chiusi a maggio, e la lettura:
  *"la previdenza potrebbe essere l'ultimo conto prima dell'addio"*. (Dice che la wallet share è "forse
  sotto il 30%": in realtà è 35%, è una sua stima.)
  Con Ibarra (non ancora provata): previdenza aperta 1,9 M$, Managed Portfolio chiuso a luglio e Trust ad
  agosto: due chiusure in due mesi.
- **Da evitare:** chiedere l'asset allocation della tua Hannah confrontata con gli altri High Net Worth.
  Reyes risulta avere *meno* liquidità della media e la risposta contraddice la storia. Con Ibarra non è
  stata provata: evitala.

## Il messaggio di valore
- **Da reattivo a proattivo:** le chiusure parziali si vedono mesi prima che il cliente se ne vada.
- **Il dato dove lavora il consulente:** gli stessi dati del CRM alimentano dashboard, metriche e Concierge.
- **Dall'insight all'azione in un clic:** dal grafico al cliente, dal cliente al task nel CRM.
- **Self-service per chi non è analista:** domande in linguaggio normale, nessun report da aspettare.
- **Il ritorno:** ~20 M$ di patrimonio High Net Worth persi in sei mesi. Trattenerne anche una parte ripaga
  la piattaforma.

---

## Note per chi prepara l'org
*Il sale può saltare questa sezione.*

**I numeri nel dettaglio.** Calcolati sui dati della build del 30/10/2026; i valori "a schermo" letti in
dashboard il 05/11/2026.

| Segnale | Prima | Oggi |
|---|---|---|
| AUM totale | ~581 M$ un anno fa | ~559 M$ (−4%) |
| AUM High Net Worth | ~155 M$ sei mesi fa | ~136 M$ (−13%) |
| Net New Assets al mese | ~9 M$ | ~4,7 M$ negli ultimi 3 mesi; da inizio anno 73,5 M$ = 77% del goal di 96 M$ |
| Churn High Net Worth | ~2% al mese | 4,4% da inizio anno, 18,5% nell'ultimo mese |
| Churn medio da inizio anno | goal ≤ 2% | 2,8% |
| Wallet share media | goal 42% | 39,3% da inizio anno, 37,1% nell'ultimo mese |
| Conti chiusi dagli High Net Worth | 3 nei sei mesi precedenti | 26 negli ultimi sei mesi (tutti gli altri clienti insieme: 7) |
| Quali conti chiudono gli HNW (ultimi 6 mesi) | — | Brokerage 11 · Managed Portfolio 7 · Cash Management 5 · Trust 3 · Retirement 0 |
| Liquidità nei portafogli | ~30% negli altri segmenti | ~40% negli High Net Worth |
| Obiettivi "Off Track" | 6% Mass Affluent · 17% Ultra HNW | 43% degli High Net Worth |

A schermo il 05/11/2026: AUM 559 M$ (−3,7%), Net New Assets 82,4 M$ (85,7% del goal di 96 M$), churn
2,61%, wallet share 39,4%, Accounts Closed 47 (+17,5% sull'anno prima).

**Perché i numeri cambiano.** Il semantic model sposta le date in modo che l'ultimo mese dei dati coincida
con il mese corrente: un mese dopo la build, i dati di ottobre appaiono come novembre. Per questo i valori
"da inizio anno" e "this quarter" cambiano con il mese (es. a novembre Accounts Closed da inizio anno vale
47, non 45). Saldi di conti, posizioni e obiettivi non hanno data e restano fissi.

**Come si calcola il Client Churn Rate.** Media del flag `churn_flag` (1 = il cliente ha un evento di
abbandono nel mese) su tutte le righe cliente-mese del periodo. Il riquadro lo calcola su tutti i clienti;
il grafico Churn Rate by Segment usa lo stesso calcolo diviso per segmento.

**Dettagli tecnici.**
- I clienti sono Person Account etichettati `TNB_Demo__c = acme_wealth_advisor_fsc`, nell'app **Acme
  Wealth**. Conti, posizioni e obiettivi sono oggetti custom che imitano FSC.
- Conti, posizioni e obiettivi sono valori attuali, senza data: il filtro periodo della dashboard non li
  sposta. Per questo il grafico "Balance by Account Type" è stato tolto (05/11/2026).
- La liquidità è alta per tutti (~30%) perché i conti Cash Management sono quasi solo liquidità.
- I goal valgono sull'anno solare: se cambi il periodo della dashboard, spariscono dai riquadri. Nei
  riquadri con un goal, il goal prende il posto del confronto con il periodo precedente.
- Priorità High e stato Not Started del task li imposta il pulsante Create Follow-up Task.
- **Concierge in un'org nuova:** serve un agente attivo creato dal modello *Analytics and Visualization V2*
  (Agentforce Studio), un permission set che dia l'accesso all'utente, il toggle **Turn On AI Features** in
  Tableau Next → Administration → Admin Home (senza, risponde sempre "unexpected error") e **Analytics
  Agent Readiness** sul semantic model. Su ClaudeOrg è già tutto configurato (Tableau Next Concierge).
