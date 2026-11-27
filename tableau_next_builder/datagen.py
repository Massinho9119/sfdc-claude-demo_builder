"""Helper per i generatori di dati sintetici.

Ogni pacchetto demo ha un generator.py con una funzione:

    def generate(ctx) -> dict[str, pandas.DataFrame]

che restituisce un DataFrame per ogni chiave di `tables` in demo.yaml.
`ctx` è un GenContext: date, segnale e utilità comuni già pronte.
"""
import importlib.util
from datetime import date

import numpy as np
import pandas as pd


class GenContext:
    def __init__(self, spec, today=None):
        self.spec = spec
        self.today = today or date.today()
        months = spec.history_months
        y, m = divmod(self.today.year * 12 + (self.today.month - 1) - months, 12)
        self.start_date = date(y, m + 1, 1)
        self.signal_onset = spec.signal_onset
        self.signal_duration = spec.signal_duration
        # Seed globale (compatibile con gli script originali che usano np.random.*)
        np.random.seed(spec.seed)
        self.rng = np.random

    @property
    def months(self):
        """Primo giorno di ogni mese, dalla data di inizio a oggi."""
        return pd.date_range(self.start_date, self.today, freq="MS")

    @property
    def days(self):
        return pd.date_range(self.start_date, self.today, freq="D")

    def months_from_today(self, d):
        return (d.year - self.today.year) * 12 + (d.month - self.today.month)

    def signal_ramp(self, d, onset=None, duration=None):
        """0 prima dell'inizio del segnale, sale linearmente fino a 1 in `duration` mesi."""
        onset = self.signal_onset if onset is None else onset
        duration = self.signal_duration if duration is None else duration
        mft = self.months_from_today(d)
        if mft <= onset:
            return 0.0
        return min(1.0, (mft - onset) / duration)

    @staticmethod
    def seasonality(d, amplitude=0.1, peak_month=12):
        """Fattore stagionale sinusoidale (1 ± amplitude) con picco nel mese indicato."""
        return 1 + amplitude * np.cos(2 * np.pi * (d.month - peak_month) / 12)

    @staticmethod
    def calendar_columns(d):
        """Colonne di calendario standard per una riga di fatto."""
        return {
            "month_key": int(d.strftime("%Y%m")),
            "year": d.year,
            "quarter": ((d.month - 1) // 3) + 1,
            "month_name": d.strftime("%B"),
        }

    @staticmethod
    def names(prefix, n):
        """Nomi fittizi stabili: 'Advisor A1', 'Advisor B1', ..."""
        return [f"{prefix} {chr(65 + i % 26)}{i // 26 + 1}" for i in range(n)]


def load_generator(pack_dir):
    path = pack_dir / "generator.py"
    if not path.exists():
        raise FileNotFoundError(f"generator.py mancante in {pack_dir}")
    module_spec = importlib.util.spec_from_file_location(f"generator_{pack_dir.name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    if not hasattr(module, "generate"):
        raise AttributeError(f"{path} deve definire generate(ctx)")
    return module.generate


def generate_data(spec, today=None):
    ctx = GenContext(spec, today)
    gen = load_generator(spec.pack_dir)
    frames = gen(ctx)
    missing = set(spec.tables) - set(frames)
    extra = set(frames) - set(spec.tables)
    if missing or extra:
        raise ValueError(f"generate() deve restituire esattamente le tabelle {sorted(spec.tables)}; "
                         f"mancanti={sorted(missing)} in più={sorted(extra)}")
    # Ordina le colonne come in demo.yaml (= ordine dello schema Data Cloud)
    out = {}
    for key, df in frames.items():
        cols = list(spec.tables[key]["fields"])
        absent = [c for c in cols if c not in df.columns]
        unknown = [c for c in df.columns if c not in cols]
        if absent or unknown:
            raise ValueError(f"Tabella {key}: colonne mancanti nei dati {absent}, "
                             f"colonne non dichiarate in demo.yaml {unknown}")
        out[key] = df[cols]
    return out, ctx
