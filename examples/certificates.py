"""Certificate API examples.

Shows certificate search (CertsQL) and certificate events using both the
standalone CertsAPI client and the umbrella API object.

Set DT_KEY before running:
    export DT_KEY=your_api_key
"""
import os

from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.certs import CertsAPI

# --- Standalone client (no username needed for HEADER auth) ---
auth = DTAuth(None, os.environ["DT_KEY"])
client = CertsAPI(auth, rate_limit=False)

# --- Certificate search ---
# query_string must begin with '# CertsQL-1.0' on its own line.
# CertsQL uses keyword operators (equals, contains, between, ...) — not '='.
query = "# CertsQL-1.0\nsubject_organization equals \"Example Corp\""
results = client.certificates_search(query, limit=10)

print("=== Search results ===")
for cert in results:
    print(cert.get("sha256"), cert.get("subject_common_name"))

# Paginate: pass results["cursor"] back until it is None
cursor = results["cursor"]
while cursor:
    page = client.certificates_search(query, limit=10, cursor=cursor)
    for cert in page:
        print(cert.get("sha256"))
    cursor = page["cursor"]

# --- Certificate events by hostname ---
print("\n=== Events by hostname ===")
events = client.certificates_events(hostname="example.com", limit=5)
for event in events:
    print(event)

# --- Certificate events by IP ---
print("\n=== Events by IP ===")
events = client.certificates_events(ip="93.184.216.34", limit=5)
for event in events:
    print(event)

# --- Certificate events by SHA-256 fingerprint ---
# sha256 must be a 64-character hex string (no colons).
sha = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
print("\n=== Events by SHA-256 ===")
events = client.certificates_events(sha256=sha, limit=5)
for event in events:
    print(event)

# The response key for sha256 events is 'active_events', not 'events':
print(events.data().get("active_events", []))

# --- CTL events (certificate transparency log entries for a cert) ---
print("\n=== CTL events ===")
ctl = client.certificates_events(sha256=sha, ctl=True)
for entry in ctl:
    print(entry)

# --- New operators (IDEV-2732) ---

# 'within' — certificates expiring in the next 30 days
print("\n=== Expiring within 30 days ===")
expiring_query = '# CertsQL-1.0\nvalidity_not_after within "the next 30 days"'
expiring = client.certificates_search(expiring_query, limit=5)
for cert in expiring:
    print(cert.get("sha256"), cert.get("validity_not_after"))

# 'contains_ip' — IP range subfield with new operator
print("\n=== IP range contains_ip ===")
ip_query = '# CertsQL-1.0\nname_constraints.permitted_ip_ranges contains_ip "10.1.2.3"\nAND\nis_self_signed does_not_equal true'
ip_results = client.certificates_search(ip_query, limit=5)
for cert in ip_results:
    print(cert.get("sha256"))

# Part field dot notation — email domain
print("\n=== Email domain part field ===")
email_query = '# CertsQL-1.0\nsubject_email_address.domain equals "example.com"'
email_results = client.certificates_search(email_query, limit=5)
for cert in email_results:
    print(cert.get("sha256"))

# --- Schema lookup (discover sortable fields and operators) ---
print("\n=== Certificate search schema ===")
schema = client.certificates_search_schema()
print(schema.data())

# --- Via the umbrella API (equivalent to the above) ---
# from domaintools import API
# api = API(None, os.environ["DT_KEY"])
# results = api.certificates_search(query, limit=10)
# events  = api.certificates_events(hostname="example.com")
# schema  = api.certs.certificates_search_schema()
