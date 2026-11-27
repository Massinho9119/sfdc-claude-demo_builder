"""Strumenti sull'org prima di una demo: controllo dei prerequisiti e reset dei task di prova.

  check()        — SOLA LETTURA. Verifica in pochi secondi che l'org abbia quello che serve
                   (amministratore, Data Cloud, connettore CRM, Tableau Next, Concierge) e, con un
                   pacchetto, i requisiti della demo (Person Account, foto, Agent Readiness).
  find_tasks()   — i task creati dal pulsante della dashboard sui record della demo.
  delete_tasks() — li cancella (chi chiama chiede conferma prima).
"""
from . import crm, crm_app

OK, WARN, ERR, INFO = "ok", "warn", "err", "info"
ICON = {OK: "✅", WARN: "⚠️ ", ERR: "❌", INFO: "ℹ️ "}
CONNECTOR_PERMSET = crm.CONNECTOR_PERMSET


def _soql(client, q):
    r = client.call("GET", "dc_api", "/query", params={"q": q})
    return r.json().get("records", []) if r.ok else None


def _quote(values):
    return ", ".join("'" + str(v).replace("'", "\\'") + "'" for v in values)


# ── Controllo dell'org ───────────────────────────────────────────────────────
def check_org(client):
    """Prerequisiti comuni a tutte le demo. Restituisce [(livello, voce, dettaglio)]."""
    res = []

    r = client.http.get(f"{client.sf_instance}/services/oauth2/userinfo", headers=client.sf_headers)
    user_id = r.json().get("user_id") if r.ok else None
    users = _soql(client, f"SELECT Username, Profile.Name, Profile.PermissionsModifyAllData FROM User "
                          f"WHERE Id = '{user_id}'") if user_id else None
    if users:
        u = users[0]
        prof = u.get("Profile") or {}
        if prof.get("PermissionsModifyAllData"):
            res.append((OK, "Utente amministratore", f"{u['Username']} ({prof.get('Name')})"))
        else:
            res.append((ERR, "Utente amministratore",
                        f"{u['Username']} ha il profilo {prof.get('Name')}: serve un amministratore "
                        "(la build crea oggetti, permission set e Flow)"))
    else:
        res.append((WARN, "Utente amministratore", "non verificabile"))

    r = client.call("GET", "dc_api", "/ssot/data-streams", params={"limit": 1})
    res.append((OK, "Data Cloud attivo", "") if r.ok else
               (ERR, "Data Cloud attivo", "le API di Data Cloud non rispondono: Data Cloud è attivo nell'org?"))

    try:
        name = crm.crm_connector(client)
        res.append((OK, "Connettore Salesforce CRM in Data Cloud", name))
    except Exception:
        res.append((ERR, "Connettore Salesforce CRM in Data Cloud",
                    "manca: Setup → Data Cloud → Salesforce CRM, collega l'org (connettore 'Home')"))

    ps = _soql(client, f"SELECT Id FROM PermissionSet WHERE Name = '{CONNECTOR_PERMSET}'")
    res.append((OK, "Permission set del connettore", CONNECTOR_PERMSET) if ps else
               (ERR, "Permission set del connettore", f"'{CONNECTOR_PERMSET}' non trovato"))

    r = client.call("GET", "sem", "/tableau/workspaces")
    res.append((OK, "Tableau Next attivo", f"{len(r.json().get('workspaces', []))} workspace") if r.ok else
               (ERR, "Tableau Next attivo", "le API di Tableau Next non rispondono"))

    agents = _soql(client, "SELECT BotDefinition.MasterLabel, Status FROM BotVersion "
                           "WHERE Status = 'Active' AND BotDefinition.MasterLabel LIKE '%Concierge%'")
    if agents:
        res.append((OK, "Agente Concierge attivo", agents[0]["BotDefinition"]["MasterLabel"]))
    else:
        res.append((WARN, "Agente Concierge attivo",
                    "nessun agente 'Concierge' attivo: crealo in Agentforce Studio dal modello "
                    "'Analytics and Visualization V2' e dai l'accesso all'utente con un permission set"))

    res.append((INFO, "Opzione 'Turn On AI Features'",
                "non verificabile da qui: controlla in Tableau Next → Administration → Admin Home"))
    return res


def check_pack(client, spec):
    """Requisiti della singola demo e, se è già nell'org, lo stato di Concierge."""
    res = []
    if any(t.get("crm_object") == "PersonAccount" for t in spec.tables.values()):
        rt = _soql(client, "SELECT Id FROM RecordType WHERE SobjectType = 'Account' "
                           "AND IsPersonType = true AND IsActive = true")
        res.append((OK, "Person Account attivi", "") if rt else
                   (ERR, "Person Account attivi", "la demo usa i Person Account, che non sono attivi nell'org"))

    photos = (spec.crm_app.get("profile_card") or {}).get("photos") or {} if crm_app.enabled(spec) else {}
    names = sorted({u.split("/resource/")[1].split("/")[0] for u in photos.values() if "/resource/" in u})
    if names:
        found = {r["Name"] for r in _soql(client, f"SELECT Name FROM StaticResource WHERE Name IN ({_quote(names)})")
                 or []}
        missing = [n for n in names if n not in found]
        res.append((OK, "Foto della scheda cliente", ", ".join(photos)) if not missing else
                   (WARN, "Foto della scheda cliente",
                    f"risorsa {', '.join(missing)} assente: la scheda mostrerà le iniziali"))

    r = client.call("GET", "sem", f"/ssot/semantic/models/{spec.model_api_name}")
    if not r.ok:
        res.append((INFO, "Demo nell'org", f"non ancora caricata (workspace {spec.workspace})"))
    elif r.json().get("agentEnabled"):
        res.append((OK, "Demo nell'org, pronta per Concierge", "Analytics Agent Readiness attivo"))
    else:
        res.append((WARN, "Demo nell'org, pronta per Concierge",
                    "Analytics Agent Readiness non attivo: Data 360 → Semantic Model → AI Optimization"))
    return res


# ── Reset dei task di prova ──────────────────────────────────────────────────
def button_table(spec):
    """La tabella su cui il pulsante della dashboard crea i task, oppure None."""
    if not crm.has_follow_up_flow(spec):
        return None
    return spec.dashboard["table"]["button"]["table"]


def demo_records_query(spec, key):
    """SOQL degli Id dei record della demo nella tabella `key`."""
    obj = crm.object_api(spec, key)
    where = f" WHERE {crm.DEMO_TAG_FIELD} = '{spec.workspace}'" if crm.is_standard(spec, key) else ""
    return f"SELECT Id FROM {obj}{where}"


def tasks_query(spec, key):
    return ("SELECT Id, Subject, ActivityDate, What.Name FROM Task "
            f"WHERE WhatId IN ({demo_records_query(spec, key)}) ORDER BY What.Name")


def find_tasks(client, spec):
    key = button_table(spec)
    if not key:
        return []
    recs = _soql(client, tasks_query(spec, key))
    if recs is None:
        raise RuntimeError("Lettura dei task non riuscita")
    return recs


def delete_tasks(client, ids):
    """Cancella i task (a blocchi di 200). Restituisce il numero di task cancellati."""
    done = 0
    for i in range(0, len(ids), 200):
        r = client.call("DELETE", "dc_api", "/composite/sobjects",
                        params={"ids": ",".join(ids[i:i + 200]), "allOrNone": "false"})
        if r.ok:
            done += sum(1 for x in r.json() if x.get("success"))
    return done
