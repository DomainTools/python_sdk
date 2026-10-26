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

# --- Via the umbrella API (equivalent to the above) ---
# from domaintools import API
# api = API(None, os.environ["DT_KEY"])
# results = api.certificates_search(query, limit=10)
# events  = api.certificates_events(hostname="example.com")
