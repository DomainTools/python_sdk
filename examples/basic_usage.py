from domaintools import API

dt_api = API(USER_NAME, KEY)

# google.com is a low-risk domain: its risk score is 0 and the response has no
# threat_profile component, so threats and evidence print as "none".
# To see populated threats and evidence, try a known-malicious domain instead:
# DOMAIN = "helpmanageaccounts.com"
DOMAIN = "google.com"

result = dt_api.iris_enrich(DOMAIN)
print(result.data())

for domain in result:
    domain_risk = domain.get("domain_risk") or {}
    print(f"{domain['domain']}: risk score {domain_risk.get('risk_score')}")

    # components is a list of {"name": ..., "risk_score": ...}; threat_profile is found by name
    # and is the only component that carries "threats" and "evidence".
    threat_profile = next(
        (c for c in domain_risk.get("components", []) if c.get("name") == "threat_profile"),
        {},
    )
    threats = threat_profile.get("threats", [])
    evidence = threat_profile.get("evidence", [])
    print(f"  threats:  {', '.join(threats) if threats else 'none'}")
    print(f"  evidence: {', '.join(evidence) if evidence else 'none'}")
