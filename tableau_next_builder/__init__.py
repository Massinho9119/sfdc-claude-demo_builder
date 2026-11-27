"""Tableau Next Demo Builder — libreria condivisa.

Ogni demo è un "pacchetto" in industries/<industry>/<use_case>/ composto da:
  - demo.yaml     specifica dichiarativa (tabelle, metriche, viz, dashboard, Concierge)
  - generator.py  generazione dei dati sintetici con i segnali di business

La libreria trasforma la specifica nei payload delle API e li invia.
Nessuna demo deve più contenere chiamate API scritte a mano.
"""
__version__ = "0.1.0"
