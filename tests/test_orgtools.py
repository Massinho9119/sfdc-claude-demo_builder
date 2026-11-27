#!/usr/bin/env python3
"""Test offline di orgtools: controllo dell'org (--check) e reset dei task di prova (--reset).

Un client finto risponde alle chiamate come farebbe un'org: nessuna org necessaria.
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tableau_next_builder import orgtools  # noqa: E402
from tableau_next_builder.spec import load_spec  # noqa: E402

FSC = ROOT / "industries" / "fins" / "wealth_advisor_fsc"
RETAIL = ROOT / "industries" / "retl" / "regional_retail_director"
FAILS = []


def check(label, cond):
    print(f"  {'✅' if cond else '❌'} {label}")
    if not cond:
        FAILS.append(label)


class Resp:
    def __init__(self, ok=True, data=None):
        self.ok, self._data = ok, data if data is not None else {}

    def json(self):
        return self._data


class FakeClient:
    """Org finta: `soql` mappa un pezzo di query → record; `down` = API che non rispondono."""
    sf_instance, sf_headers = "https://x.my.salesforce.com", {}

    def __init__(self, soql=None, down=(), admin=True, agent_enabled=True):
        self.soql, self.down, self.deleted = soql or {}, set(down), []
        self.admin, self.agent_enabled = admin, agent_enabled
        self.http = self

    def get(self, url, **kw):          # /services/oauth2/userinfo
        return Resp(data={"user_id": "005X"})

    def must(self, method, api, path, what, **kw):
        r = self.call(method, api, path, **kw)
        if not r.ok:
            raise RuntimeError(f"{what} fallito")
        return r

    def call(self, method, api, path, **kw):
        if method == "DELETE":
            ids = kw["params"]["ids"].split(",")
            self.deleted += ids
            return Resp(data=[{"id": i, "success": True} for i in ids])
        if path == "/query":
            q = kw["params"]["q"]
            if "FROM User" in q:
                return Resp(data={"records": [{"Username": "u@x", "Profile": {
                    "Name": "System Administrator" if self.admin else "Standard User",
                    "PermissionsModifyAllData": self.admin}}]})
            for part, recs in self.soql.items():
                if part in q:
                    return Resp(data={"records": recs})
            return Resp(data={"records": []})
        if path == "/ssot/connections":
            return Resp(ok="connector" not in self.down,
                        data={"connections": [{"alias": "Home", "name": "SalesforceDotCom_Home"}]})
        if path.startswith("/ssot/semantic/models/"):
            return Resp(ok="model" not in self.down, data={"agentEnabled": self.agent_enabled})
        name = "datacloud" if "data-streams" in path else "tableau" if "workspaces" in path else path
        return Resp(ok=name not in self.down, data={"workspaces": [{}, {}]})


GOOD_ORG = {"FROM PermissionSet": [{"Id": "0PS"}],
            "FROM BotVersion": [{"BotDefinition": {"MasterLabel": "Tableau Next Concierge"}}],
            "IsPersonType": [{"Id": "012"}],
            "FROM StaticResource": [{"Name": "SDO_Service_ContactImageResources"}]}


def levels(results):
    return {label: level for level, label, _ in results}


def main():
    fsc, retail = load_spec(FSC), load_spec(RETAIL)

    print("\n  Controllo dell'org")
    res = orgtools.check_org(FakeClient(GOOD_ORG)) + orgtools.check_pack(FakeClient(GOOD_ORG), fsc)
    check("Org completa: nessun errore né avviso",
          not [r for r in res if r[0] in (orgtools.ERR, orgtools.WARN)])
    check("'Turn On AI Features' segnalato come da verificare a mano",
          levels(res).get("Opzione 'Turn On AI Features'") == orgtools.INFO)

    lv = levels(orgtools.check_org(FakeClient({}, down={"datacloud", "tableau", "connector"}, admin=False)))
    check("Utente non amministratore → errore", lv["Utente amministratore"] == orgtools.ERR)
    check("Data Cloud spento → errore", lv["Data Cloud attivo"] == orgtools.ERR)
    check("Connettore CRM mancante → errore", lv["Connettore Salesforce CRM in Data Cloud"] == orgtools.ERR)
    check("Tableau Next spento → errore", lv["Tableau Next attivo"] == orgtools.ERR)
    check("Concierge mancante → solo avviso", lv["Agente Concierge attivo"] == orgtools.WARN)

    lv = levels(orgtools.check_pack(FakeClient({}, agent_enabled=False), fsc))
    check("Person Account spenti con demo FSC → errore", lv["Person Account attivi"] == orgtools.ERR)
    check("Foto assenti → avviso (la scheda mostra le iniziali)", lv["Foto della scheda cliente"] == orgtools.WARN)
    check("Agent Readiness spento → avviso", lv["Demo nell'org, pronta per Concierge"] == orgtools.WARN)
    lv = levels(orgtools.check_pack(FakeClient(GOOD_ORG, down={"model"}), retail))
    check("Demo non caricata → solo informazione", lv["Demo nell'org"] == orgtools.INFO)
    check("Demo senza Person Account: controllo non eseguito", "Person Account attivi" not in lv)

    print("\n  Reset dei task di prova")
    q = orgtools.tasks_query(fsc, orgtools.button_table(fsc))
    check("Solo i task sui record etichettati con la demo",
          "WhatId IN (SELECT Id FROM Account WHERE TNB_Demo__c = 'acme_wealth_advisor_fsc')" in q)
    check("Demo senza pulsante: nessun task cercato", orgtools.button_table(retail) is None
          and orgtools.find_tasks(FakeClient(), retail) == [])
    tasks = [{"Id": f"00T{i:03d}"} for i in range(250)]
    fake = FakeClient({"FROM Task": tasks})
    found = orgtools.find_tasks(fake, fsc)
    done = orgtools.delete_tasks(fake, [t["Id"] for t in found])
    check("Cancellazione a blocchi di 200 (250 task → tutti cancellati)", done == 250 and len(fake.deleted) == 250)

    if FAILS:
        print(f"\n  ❌ {len(FAILS)} controlli falliti")
        return 1
    print("\n  ✅ Strumenti sull'org OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
