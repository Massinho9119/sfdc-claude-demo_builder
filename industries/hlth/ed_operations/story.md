# NorthStar Health Network — ED Operations · La storia da raccontare

> Numeri verificati in Data Cloud il 15/10/2026. I dati si spostano con la data della build
> (l'ultimo mese è sempre quello corrente): i valori restano simili, arrotonda pure.

## In una frase
**Crisi del flusso pazienti in pronto soccorso**, con un colpo di scena: la causa non è quella che
tutti pensano. Non servono più medici, serve liberare i letti più in fretta.

## Il cliente e la persona
NorthStar Health Network: 8 ospedali in 4 regioni (3 urbani grandi, 3 suburbani, 2 rurali).
Protagonista: l'**Hospital Operations Director**, che risponde al board di attese e soddisfazione
e deve decidere dove investire.

## La storia
> "Da sei mesi le attese in pronto soccorso salgono in tutta la rete e i pazienti sono sempre meno
> soddisfatti. La reazione istintiva è: arrivano più pazienti, assumiamo personale. Ma i dati raccontano
> un'altra cosa: i pazienti sono gli stessi, il personale è lo stesso. Quello che è cambiato è quanto ci
> mettiamo a liberare e preparare un letto. Il collo di bottiglia non è clinico, è operativo."

| Indicatore | Prima | Ultimi 3 mesi |
|---|---|---|
| Attesa media in pronto soccorso | 38,6 min | **47,9 min (+24%)** |
| Soddisfazione pazienti (1–5) | 4,04 | **3,26 (−19%)** |
| Tempo di riassetto letto, ospedali urbani | 120 min | **~148 min (+24%)** |
| Visite al giorno (media rete) | 163,5 | 164,2 (**stabile**) |
| Ore di personale al giorno | 394 | 395 (**stabile**) |

## Percorso (circa 10 minuti)
1. **Dashboard: i tre KPI in alto** (attesa, soddisfazione, riassetto letti). *"Tutti e tre vanno nella direzione sbagliata."*
2. **ED Wait Time Trend:** piatta per 18 mesi, poi sale per 6. *"Non è un picco stagionale: è strutturale."*
3. **Patient Satisfaction by Hospital:** i tre urbani (Summit Health, NorthStar Memorial, Parkview) in fondo, sotto 3,1.
   *"Colpisce di più dove i volumi sono più alti."*
4. **Visit Volume by Day of Week:** weekend ~15% più carico (~180 contro ~157 visite), ma il volume **totale
   non è cambiato**. *"Quindi non è la domanda a far salire le attese."* Qui si smonta la prima ipotesi.
5. **Bed Turnover by Region:** il riassetto dei letti è salito quanto le attese. *"Ecco la causa: letti
   occupati o in pulizia troppo a lungo, pazienti in sala d'attesa."*
6. **Concierge:** *"Ora vediamo cosa succede quando il Direttore fa semplicemente una domanda."*
   - "Which hospitals have the longest wait times?" → i tre urbani, sopra i 57 minuti.
   - "What's driving the increase in wait times?" → collega le attese al riassetto letti, non al volume.
   - **Bonus:** "Which hospitals have a housekeeping bottleneck?" → Concierge chiede come definirlo
     (es. "riassetto sopra i 130 minuti") e crea il calcolo al volo.

## Il messaggio di valore
- **Decisioni giuste, non istintive:** senza dati si sarebbe assunto personale (costo alto, causa sbagliata).
  I dati indicano un intervento mirato ed economico: pulizie, dimissioni, gestione letti.
- **Dalla domanda alla risposta in secondi**, senza aspettare l'analista.
- **Una sola verità:** "attesa", "soddisfazione", "riassetto" definiti una volta, per tutti gli ospedali e per l'AI.
- **Si misura l'effetto:** dopo l'intervento, la stessa dashboard mostra se le attese tornano sotto i 40 minuti.

## Attenzione
- La guida automatica dice che Northeast e West hanno il riassetto più lungo: è vero solo perché lì ci sono
  gli ospedali urbani più grandi. Anche South (Parkview) ha valori quasi identici.
  Di' piuttosto: **"gli ospedali urbani sono i più colpiti, in ogni regione"**.
