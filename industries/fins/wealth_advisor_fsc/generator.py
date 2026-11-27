"""Dati sintetici — Acme Financial / Wealth Advisor in stile Financial Services Cloud.

Storia del churn High Net Worth, con oggetti che imitano FSC
(cliente, conti, posizioni, obiettivi). Nel segmento High Net Worth, da 6 mesi fa:
  - AUM -20%, net new assets in forte calo, wallet share 45% → 35%, churn mensile 2% → 8%
  - i conti vengono chiusi (prima conto titoli e gestioni, poi il resto)
  - nei conti ancora aperti la quota di liquidità sale (il cliente prepara il trasferimento)
  - gli obiettivi finanziari risultano più spesso "Off Track"
Gli altri segmenti restano stabili (contrasto utile per Concierge).
"""
import numpy as np
import pandas as pd

N_CLIENTS = 150
N_ADVISORS = 12
REGIONS = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
SEGMENTS = ["Mass Affluent", "High Net Worth", "Ultra High Net Worth"]
TIERS = ["Bronze", "Silver", "Gold", "Platinum"]
RISK_PROFILES = ["Conservative", "Moderate", "Growth", "Aggressive"]

ACCOUNT_TYPES = ["Brokerage", "Managed Portfolio", "Retirement", "Cash Management", "Trust"]
# Ordine di chiusura per chi se ne va: prima i conti "liquidi", la previdenza per ultima
CLOSE_ORDER = ["Brokerage", "Managed Portfolio", "Cash Management", "Trust", "Retirement"]
ASSET_CLASSES = ["Equities", "Fixed Income", "Funds and ETFs", "Alternatives", "Cash"]
BASE_MIX = [0.45, 0.25, 0.15, 0.07, 0.08]
GOAL_TYPES = ["Retirement", "Education", "Home Purchase", "Wealth Transfer"]

# Anagrafica da Person Account: nomi, contatti e città realistici (dati inventati, email @example.com)
FIRST_NAMES = ["Laura", "James", "Maria", "David", "Sophie", "Michael", "Olivia", "Daniel", "Emma", "Robert",
               "Grace", "Thomas", "Hannah", "William", "Chloe", "Richard", "Isabel", "Andrew", "Natalie", "Kevin",
               "Rachel", "Brian", "Megan", "Steven", "Julia", "Anthony", "Claire", "Marcus", "Elena", "Patrick",
               "Diana", "Gregory", "Vanessa", "Jonathan", "Priya", "Victor", "Amara", "Samuel", "Lucia", "Ethan"]
LAST_NAMES = ["Bennett", "Okafor", "Thompson", "Nakamura", "Rossi", "Patel", "Hughes", "Fischer", "Morales",
              "Sullivan", "Chen", "Whitaker", "Delgado", "Brooks", "Lindqvist", "Harper", "Kowalski", "Reyes",
              "Gallagher", "Duval", "Ashford", "Mensah", "Caldwell", "Ibarra", "Novak", "Pereira", "Sinclair",
              "Vance", "Holloway", "Marquez"]
CITIES = {
    "Northeast": [("Boston", "MA", 617), ("New York", "NY", 212), ("Philadelphia", "PA", 215)],
    "Southeast": [("Atlanta", "GA", 404), ("Miami", "FL", 305), ("Charlotte", "NC", 704)],
    "Midwest": [("Chicago", "IL", 312), ("Minneapolis", "MN", 612), ("Columbus", "OH", 614)],
    "West": [("San Francisco", "CA", 415), ("Seattle", "WA", 206), ("Los Angeles", "CA", 213)],
    "Southwest": [("Phoenix", "AZ", 602), ("Dallas", "TX", 214), ("Austin", "TX", 512)],
}
AGE_RANGE = {"Mass Affluent": (32, 60), "High Net Worth": (42, 70), "Ultra High Net Worth": (50, 78)}


def _people(extra, n):
    """n combinazioni nome+cognome distinte."""
    pairs = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    idx = extra.choice(len(pairs), size=n, replace=False)
    return [pairs[i] for i in idx]


def _profile(extra, client, first, last, today):
    city, state, area = CITIES[client["region"]][extra.randint(0, 3)]
    lo, hi = AGE_RANGE[client["segment"]]
    age = extra.randint(lo, hi + 1)
    birth = pd.Timestamp(today.year - age, extra.randint(1, 13), extra.randint(1, 29)).date()
    # Le clienti della storia hanno la foto nella scheda (demo.yaml, profile_card.photos): età coerente
    # con la foto. Sovrascritta dopo le estrazioni, così il resto dei dati non cambia.
    if (first, last) == ("Hannah", "Reyes"):
        birth = pd.Timestamp(today.year - 36, 6, 14).date()
    elif (first, last) == ("Hannah", "Ibarra"):
        birth = pd.Timestamp(today.year - 48, 4, 16).date()
    return {
        "first_name": first,
        "last_name": last,
        "email": f"{first}.{last}@example.com".lower(),
        "phone": f"({area}) 555-{extra.randint(1000, 10000)}",
        "city": city,
        "state": state,
        "birthdate": birth,
    }


def _accounts_for(rnd, client, idx):
    """2–4 conti per cliente (Trust solo per i patrimoni più alti)."""
    types = ["Brokerage", "Retirement", "Cash Management", "Managed Portfolio"]
    if client["segment"] != "Mass Affluent":
        types.append("Trust")
    n = rnd.randint(2, 5)
    chosen = list(rnd.choice(types, size=min(n, len(types)), replace=False))
    out = []
    for j, t in enumerate(chosen):
        open_year = rnd.randint(client["onboarding_year"], 2025)
        out.append({
            "account_id": f"FA{idx + 1:04d}{j + 1}",
            "client_id": client["client_id"],
            "account_name": f"{client['client_name']} - {t}",
            "account_type": t,
            "account_status": "Open",
            "open_date": pd.Timestamp(open_year, rnd.randint(1, 13), 1).date(),
            "close_date": "",
            "balance": 0.0,
        })
    return out


def generate(ctx):
    rnd = ctx.rng
    # Generatore separato per l'anagrafica: i numeri della storia (AUM, churn, conti) non cambiano
    extra = np.random.RandomState(4242)
    people = _people(extra, N_CLIENTS + N_ADVISORS)
    advisor_people, client_people = people[:N_ADVISORS], people[N_ADVISORS:]

    advisors = []
    for i in range(N_ADVISORS):
        advisors.append({
            "advisor_id": f"ADV{i + 1:03d}",
            "advisor_name": " ".join(advisor_people[i]),
            "region": REGIONS[i % len(REGIONS)],
            "tenure_years": rnd.randint(2, 15),
            "book_size": rnd.randint(8, 20),
        })
    df_advisors = pd.DataFrame(advisors)

    clients = []
    for i in range(N_CLIENTS):
        seg = rnd.choice(SEGMENTS, p=[0.5, 0.35, 0.15])
        clients.append({
            "client_id": f"CLI{i + 1:04d}",
            "client_name": " ".join(client_people[i]),
            "segment": seg,
            "tier": rnd.choice(TIERS),
            "region": rnd.choice(REGIONS),
            "risk_profile": rnd.choice(RISK_PROFILES),
            "advisor_id": f"ADV{rnd.randint(1, N_ADVISORS + 1):03d}",
            "onboarding_year": rnd.randint(2018, 2024),
        })
    df_clients = pd.DataFrame(clients)

    accounts = []
    for i, client in enumerate(clients):
        accounts.extend(_accounts_for(rnd, client, i))
    by_client = {}
    for a in accounts:
        by_client.setdefault(a["client_id"], []).append(a)

    def close_one(client_id, d):
        """Chiude un conto aperto del cliente, ma mai l'ultimo (la relazione resta in CRM)."""
        open_accts = [a for a in by_client[client_id] if a["account_status"] == "Open"]
        if len(open_accts) <= 1:
            return 0
        open_accts.sort(key=lambda a: CLOSE_ORDER.index(a["account_type"]))
        a = open_accts[0]
        a["account_status"] = "Closed"
        a["close_date"] = d.strftime("%Y-%m-%d")
        return 1

    rows = []
    last_aum, last_ws = {}, {}
    for d in ctx.months:
        ramp = ctx.signal_ramp(d)
        for client in clients:
            is_hnw = client["segment"] == "High Net Worth"

            if client["segment"] == "Mass Affluent":
                base_aum = rnd.uniform(200_000, 1_000_000)
            elif is_hnw:
                base_aum = rnd.uniform(1_000_000, 5_000_000)
            else:
                base_aum = rnd.uniform(5_000_000, 25_000_000)

            # Segnale: AUM HNW in calo
            aum = base_aum * (1 - ramp * 0.20) if is_hnw else base_aum * rnd.uniform(0.98, 1.08)

            nna_base = aum * 0.015
            nna = nna_base * (1 - ramp * 2.5) if is_hnw else nna_base * rnd.uniform(0.9, 1.3)

            ws_base = 0.45 if is_hnw else 0.38
            wallet_share = ws_base - ramp * 0.10 if is_hnw else ws_base * rnd.uniform(0.95, 1.05)

            churn_prob = 0.02 + ramp * 0.06 if is_hnw else 0.02
            churned = 1 if rnd.random() < churn_prob else 0

            # Conti chiusi: chi abbandona chiude un conto; gli HNW in fuga ne chiudono altri
            closed = close_one(client["client_id"], d) if churned else 0
            if is_hnw and rnd.random() < ramp * 0.08:
                closed += close_one(client["client_id"], d)
            elif rnd.random() < 0.005:
                closed += close_one(client["client_id"], d)

            revenue = aum * 0.0075
            last_aum[client["client_id"]] = aum
            last_ws[client["client_id"]] = wallet_share

            rows.append({
                "record_id": f"{client['client_id']}_{d.strftime('%Y%m')}",
                "date": d.date(),
                **ctx.calendar_columns(d),
                "client_id": client["client_id"],
                "advisor_id": client["advisor_id"],
                "segment": client["segment"],
                "tier": client["tier"],
                "region": client["region"],
                "aum": round(aum, 2),
                "net_new_assets": round(nna, 2),
                "revenue": round(revenue, 2),
                "wallet_share": round(wallet_share, 4),
                "churn_flag": churned,
                "accounts_closed": closed,
            })

    # Saldi dei conti aperti = AUM dell'ultimo mese del cliente, ripartito tra i conti
    holdings = []
    hnw_ids = {c["client_id"] for c in clients if c["segment"] == "High Net Worth"}
    for cid, accts in by_client.items():
        open_accts = [a for a in accts if a["account_status"] == "Open"]
        weights = rnd.dirichlet([2.0] * len(open_accts))
        for a, w in zip(open_accts, weights):
            a["balance"] = round(last_aum[cid] * w, 2)
            # Mix di asset: per gli HNW la liquidità sale al ~25% (preparano il trasferimento)
            mix = list(BASE_MIX)
            if cid in hnw_ids:
                mix = [0.30, 0.22, 0.13, 0.05, 0.30]
            if a["account_type"] == "Cash Management":
                mix = [0.0, 0.10, 0.0, 0.0, 0.90]
            alloc = rnd.dirichlet([m * 40 + 0.01 for m in mix])
            for k, (cls, share) in enumerate(zip(ASSET_CLASSES, alloc)):
                value = a["balance"] * share
                if value < 1_000:
                    continue
                holdings.append({
                    "holding_id": f"{a['account_id']}H{k + 1}",
                    "holding_name": f"{cls} - {a['account_name']}",
                    "account_id": a["account_id"],
                    "asset_class": cls,
                    "market_value": round(value, 2),
                })

    goals = []
    for i, client in enumerate(clients):
        is_hnw = client["segment"] == "High Net Worth"
        p = [0.30, 0.30, 0.40] if is_hnw else [0.65, 0.25, 0.10]
        scale = {"Mass Affluent": 500_000, "High Net Worth": 2_500_000}.get(client["segment"], 10_000_000)
        for j, gtype in enumerate(rnd.choice(GOAL_TYPES, size=rnd.randint(1, 3), replace=False)):
            status = rnd.choice(["On Track", "At Risk", "Off Track"], p=p)
            target = round(scale * rnd.uniform(0.4, 1.6), -3)
            progress = {"On Track": rnd.uniform(0.6, 0.95), "At Risk": rnd.uniform(0.35, 0.6),
                        "Off Track": rnd.uniform(0.1, 0.35)}[status]
            goals.append({
                "goal_id": f"FG{i + 1:04d}{j + 1}",
                "goal_name": f"{client['client_name']} - {gtype}",
                "client_id": client["client_id"],
                "goal_type": gtype,
                "goal_status": status,
                "target_amount": target,
                "current_amount": round(target * progress, 2),
            })

    # Scheda cliente: contatti, patrimonio attuale e punteggi coerenti con il segnale
    # (chi ha chiuso conti o è uscito negli ultimi 6 mesi ha un rischio di abbandono alto)
    df_fact = pd.DataFrame(rows)
    dates = pd.to_datetime(df_fact["date"])
    recent = df_fact[(dates.dt.year - ctx.today.year) * 12 + (dates.dt.month - ctx.today.month) > -6]
    recent = recent.groupby("client_id")[["accounts_closed", "churn_flag"]].sum()
    profiles = []
    for client, (first, last) in zip(clients, client_people):
        cid = client["client_id"]
        closed, churned = (recent.loc[cid] if cid in recent.index else (0, 0))
        risk = (10 + extra.uniform(0, 15) + (25 if client["segment"] == "High Net Worth" else 0)
                + 15 * min(closed, 2) + 20 * min(churned, 1))
        risk = int(np.clip(risk, 3, 97))
        ws = last_ws[cid]
        profiles.append({
            **_profile(extra, client, first, last, ctx.today),
            "current_aum": round(last_aum[cid], 2),
            "wallet_share_now": round(ws, 4),
            "net_worth": round(last_aum[cid] / ws, -3),
            "churn_risk_score": risk,
            "engagement_score": int(np.clip(100 - risk * 0.8 + extra.uniform(-8, 8), 5, 98)),
        })
    df_clients = pd.concat([df_clients, pd.DataFrame(profiles)], axis=1)

    return {
        "fact": df_fact,
        "clients": df_clients,
        "advisors": df_advisors,
        "accounts": pd.DataFrame(accounts),
        "holdings": pd.DataFrame(holdings),
        "goals": pd.DataFrame(goals),
    }
