"""Dati sintetici — NorthStar Health Network / ED Operations.

Una riga per ospedale per giorno (8 ospedali × ~24 mesi di giorni).
Segnale: negli ultimi 6 mesi (rampa lineare mensile, effetto pieno oggi)
  - tempo di attesa +30%
  - bed turnover +30%
  - soddisfazione divisa per lo stesso fattore (circa -23%)
Volume visite e ore staff restano stabili (la domanda non spiega l'aumento).
I weekend sono più carichi del 15% (attese, visite, ore staff).

Porting dello script originale: stesso seed (42), stesse distribuzioni e stesso
ordine delle estrazioni casuali; cambia solo l'avvio del segnale, che qui parte
davvero 6 mesi fa (vedi nota in fondo a generate).
"""
import pandas as pd

HOSPITALS = [
    {"hospital_id": "H001", "hospital_name": "NorthStar Memorial", "region": "Northeast", "hospital_type": "Urban", "bed_count": 450},
    {"hospital_id": "H002", "hospital_name": "Riverside Medical Center", "region": "Northeast", "hospital_type": "Suburban", "bed_count": 320},
    {"hospital_id": "H003", "hospital_name": "Valley General", "region": "Central", "hospital_type": "Rural", "bed_count": 180},
    {"hospital_id": "H004", "hospital_name": "Lakeside Regional", "region": "Central", "hospital_type": "Suburban", "bed_count": 280},
    {"hospital_id": "H005", "hospital_name": "Summit Health", "region": "West", "hospital_type": "Urban", "bed_count": 520},
    {"hospital_id": "H006", "hospital_name": "Coastal Community", "region": "West", "hospital_type": "Suburban", "bed_count": 240},
    {"hospital_id": "H007", "hospital_name": "Parkview Hospital", "region": "South", "hospital_type": "Urban", "bed_count": 380},
    {"hospital_id": "H008", "hospital_name": "Greenfield Medical", "region": "South", "hospital_type": "Rural", "bed_count": 150},
]

BASE_WAIT = {"Urban": 45, "Suburban": 35, "Rural": 28}
BASE_SATISFACTION = {"Urban": 3.8, "Suburban": 4.1, "Rural": 4.3}
BASE_TURNOVER = {"Urban": 120, "Suburban": 95, "Rural": 80}
SIGNAL_SEVERITY = 0.30   # +30% a pieno effetto


def generate(ctx):
    rnd = ctx.rng
    days = ctx.days

    rows = []
    for h in HOSPITALS:
        htype = h["hospital_type"]
        base_wait = BASE_WAIT[htype]
        base_satisfaction = BASE_SATISFACTION[htype]
        base_visits = h["bed_count"] * 0.5          # visite/giorno proporzionali ai posti letto
        base_turnover = BASE_TURNOVER[htype]
        base_staff_hours = h["bed_count"] * 1.2

        for d in days:
            dow = d.strftime("%A")
            dow_factor = 1.15 if dow in ("Saturday", "Sunday") else 1.0

            # Turno: solo etichetta, non entra nel segnale
            hour = rnd.randint(0, 24)
            shift = "Night" if hour < 8 else ("Morning" if hour < 16 else "Evening")

            # Segnale: 0 → 1 negli ultimi 6 mesi
            signal_factor = 1.0 + SIGNAL_SEVERITY * ctx.signal_ramp(d)

            wait_time = base_wait * dow_factor * signal_factor * rnd.uniform(0.85, 1.15)
            satisfaction = base_satisfaction / signal_factor * rnd.uniform(0.92, 1.08)
            satisfaction = max(1.0, min(5.0, satisfaction))   # scala 1-5
            visit_count = int(base_visits * dow_factor * rnd.uniform(0.80, 1.20))
            bed_turnover = base_turnover * signal_factor * rnd.uniform(0.90, 1.10)
            staff_hours = base_staff_hours * dow_factor * rnd.uniform(0.95, 1.05)

            rows.append({
                "record_id": f"{h['hospital_id']}_{d.strftime('%Y%m%d')}",
                "date": d.date(),
                "hospital_id": h["hospital_id"],
                "wait_time_minutes": round(wait_time, 1),
                "satisfaction_score": round(satisfaction, 2),
                "visit_count": visit_count,
                "bed_turnover_minutes": round(bed_turnover, 1),
                "staff_hours": round(staff_hours, 1),
                "day_of_week": dow,
                "shift": shift,
            })

    # Nota: lo script originale calcolava months_from_start + SIGNAL_ONSET (= mesi dall'inizio - 6),
    # quindi la rampa partiva al 7° mese di storia invece che 6 mesi fa, contro quanto
    # dichiarato nei commenti e nella documentazione ("ramps from month 18 to month 24").
    # Qui si usa ctx.signal_ramp, che implementa l'intento documentato.
    return {"fact": pd.DataFrame(rows), "hospitals": pd.DataFrame(HOSPITALS)}
