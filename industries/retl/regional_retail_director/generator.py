"""Dati sintetici — Everlane Home & Lifestyle / Regional Retail Director.

Granularità: una riga per negozio × categoria × mese (11 × 10 × 25 mesi = 2.750 righe).

Segnale (a partire da 6 mesi fa, rampa lineare su 6 mesi):
  - negozi Urban: vendite -25%; Suburban/Rural: +5%
  - categorie High demand nei negozi Urban: inventario -30%, stockout 5% → 18%
  - categorie Low demand: inventario +40% (overstock), turnover -40%

Porting fedele dello script originale: stessa logica e stessa sequenza di
chiamate a np.random (l'originale non fissava il seed; qui è 3, scelto perché lo stockout Urban/High
— solo 15 righe al mese, quindi rumoroso — emerga chiaramente).
"""
import pandas as pd

# (nome, location_type, region, square_footage)
STORE_CONFIGS = [
    # Urban (in calo)
    ("Urban Plaza NYC", "Urban", "Northeast", 8500),
    ("Downtown SF", "Urban", "West", 7200),
    ("Chicago Loop", "Urban", "Midwest", 9000),
    ("Boston Back Bay", "Urban", "Northeast", 6800),
    ("LA Arts District", "Urban", "West", 7500),
    # Suburban (stabili)
    ("Westchester Mall", "Suburban", "Northeast", 10500),
    ("Bay Area Outlet", "Suburban", "West", 12000),
    ("Oak Park Center", "Suburban", "Midwest", 9500),
    ("Atlanta Perimeter", "Suburban", "Southeast", 11000),
    # Rural (leggera crescita)
    ("Vermont Village", "Rural", "Northeast", 4500),
    ("Montana Main St", "Rural", "West", 3800),
]

# (nome, product_line, demand_tier)
CATEGORY_CONFIGS = [
    ("Bedding", "Home", "High"),
    ("Kitchen", "Home", "High"),
    ("Bath Towels", "Home", "High"),
    ("Decor", "Home", "Medium"),
    ("Furniture", "Home", "Medium"),
    ("Activewear", "Lifestyle", "Medium"),
    ("Loungewear", "Lifestyle", "Low"),
    ("Accessories", "Lifestyle", "Low"),
    ("Outerwear", "Apparel", "Low"),
    ("Basics", "Apparel", "Low"),
]


def generate(ctx):
    rnd = ctx.rng

    stores = [{"store_id": f"ST{i:03d}", "store_name": name, "location_type": loc,
               "region": region, "square_footage": sqft}
              for i, (name, loc, region, sqft) in enumerate(STORE_CONFIGS, 1)]
    categories = [{"category_id": f"CAT{i:02d}", "category_name": name,
                   "product_line": line, "demand_tier": tier}
                  for i, (name, line, tier) in enumerate(CATEGORY_CONFIGS, 1)]

    rows = []
    for d in ctx.months:
        ramp = ctx.signal_ramp(d)
        cal = ctx.calendar_columns(d)
        for store in stores:
            for cat in categories:
                is_urban = store["location_type"] == "Urban"
                is_high = cat["demand_tier"] == "High"
                is_low = cat["demand_tier"] == "Low"
                is_medium = cat["demand_tier"] == "Medium"

                # Vendite base proporzionali alla superficie e al tier di domanda
                base_sales = 50000 * (store["square_footage"] / 8000)
                if is_high:
                    base_sales *= 1.5
                elif is_low:
                    base_sales *= 0.6

                # Segnale: negozi Urban in calo, gli altri in leggera crescita
                if is_urban:
                    sales_revenue = base_sales * (1 - ramp * 0.25)
                else:
                    sales_revenue = base_sales * (1 + ramp * 0.05)
                sales_revenue *= rnd.uniform(0.9, 1.1)

                avg_price = 85 if is_high else 65 if is_medium else 45
                units_sold = int(sales_revenue / avg_price)
                transactions = int(units_sold / rnd.uniform(1.5, 2.5))
                avg_transaction = sales_revenue / transactions if transactions > 0 else 0

                # Inventario (saldo a fine mese)
                base_inventory = sales_revenue * 0.8
                if is_high and is_urban:
                    inventory_on_hand = base_inventory * (1 - ramp * 0.3)   # verso lo stockout
                elif is_low:
                    inventory_on_hand = base_inventory * (1 + ramp * 0.4)   # overstock
                else:
                    inventory_on_hand = base_inventory
                inventory_on_hand *= rnd.uniform(0.95, 1.05)

                # Turnover (rotazioni annue)
                base_turnover = 4.0 if is_high else 3.0 if is_medium else 2.5
                if is_low:
                    turnover = base_turnover * (1 - ramp * 0.4)
                else:
                    turnover = base_turnover * rnd.uniform(0.95, 1.05)

                # Stockout: 5% → 18% per High demand nei negozi Urban
                stockout_prob = 0.05 + ramp * 0.13 if (is_high and is_urban) else 0.05
                stockout_flag = 1 if rnd.random() < stockout_prob else 0

                rows.append({
                    "record_id": f"{store['store_id']}_{cat['category_id']}_{d.strftime('%Y%m')}",
                    "date": d.date(),
                    **cal,
                    "store_id": store["store_id"],
                    "category_id": cat["category_id"],
                    "location_type": store["location_type"],
                    "region": store["region"],
                    "product_line": cat["product_line"],
                    "sales_revenue": round(sales_revenue, 2),
                    "units_sold": units_sold,
                    "transactions": transactions,
                    "avg_transaction_value": round(avg_transaction, 2),
                    "inventory_on_hand": round(inventory_on_hand, 2),
                    "inventory_turnover_rate": round(turnover, 2),
                    "stockout_flag": stockout_flag,
                })

    return {"fact": pd.DataFrame(rows),
            "stores": pd.DataFrame(stores),
            "categories": pd.DataFrame(categories)}
