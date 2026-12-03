import json, re, sys

entries = json.load(open(sys.argv[1], encoding="utf-8"))
for e in entries:
    p = e.get("protoPayload", {})
    auth = p.get("authenticationInfo", {})
    who = auth.get("principalEmail", "?")
    if re.match(r"^[^@]+@(gmail\.com|.*)$", who) and not who.endswith("gserviceaccount.com"):
        who = "<내 Google 계정>"
    deleg = " | ".join(d.get("principalSubject", "") or json.dumps(d.get("firstPartyPrincipal", {}))[:80]
                       for d in auth.get("serviceAccountDelegationInfo", []))
    rev = (p.get("response") or {}).get("spec", {}).get("template", {}).get("metadata", {}).get("name", "")
    print(f"{e['timestamp'][:19]} | {p.get('methodName','').split('.')[-1]:<15} | {who} | {deleg} {rev}")
