"""Dati sintetici — Acme Financial / Wealth Advisor.

Segnale: nel segmento High Net Worth, a partire da 6 mesi fa,
  - AUM -20%, net new assets in forte calo, wallet share 45% → 35%
  - churn mensile 2% → 8%
Gli altri segmenti restano stabili (contrasto utile per Concierge).

Porting fedele dello script originale: stessa sequenza di numeri casuali
(seed 42), quindi dati identici a acme_financial_wealth_advisor_next_demo.py.
"""
import pandas as pd

N_CLIENTS = 150
N_ADVISORS = 12
REGIONS = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
SEGMENTS = ["Mass Affluent", "High Net Worth", "Ultra High Net Worth"]
TIERS = ["Bronze", "Silver", "Gold", "Platinum"]


def generate(ctx):
    rnd = ctx.rng

    advisors = []
    for i in range(N_ADVISORS):
        advisors.append({
            "advisor_id": f"ADV{i + 1:03d}",
            "advisor_name": f"Advisor {chr(65 + i % 26)}{i // 26 + 1}",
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
            "client_name": f"Client {chr(65 + i % 26)}{i // 26 + 1}",
            "segment": seg,
            "tier": rnd.choice(TIERS),
            "region": rnd.choice(REGIONS),
            "advisor_id": f"ADV{rnd.randint(1, N_ADVISORS + 1):03d}",
            "onboarding_year": rnd.randint(2018, 2024),
        })
    df_clients = pd.DataFrame(clients)

    rows = []
    for d in ctx.months:
        ramp = ctx.signal_ramp(d)
        for _, client in df_clients.iterrows():
            is_hnw = client["segment"] == "High Net Worth"

            if client["segment"] == "Mass Affluent":
                base_aum = rnd.uniform(200_000, 1_000_000)
            elif client["segment"] == "High Net Worth":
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

            revenue = aum * 0.0075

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
            })

    return {"fact": pd.DataFrame(rows), "clients": df_clients, "advisors": df_advisors}
