from domaintools import API

api = API(USER_NAME, KEY)

# All feed endpoints accept `after` as a negative integer (seconds) or ISO-8601 timestamp.
# Pass after=-60 to request the last 60 seconds of data.
#
# top=50 caps each response at 50 records. Without a limit these feeds can return
# large volumes in a single call; capping keeps example output manageable and
# avoids unintentionally exhausting rate limits during testing.

# --- Newly Observed Domains (nod) ---
# Domains seen for the first time in DNS.
for record in api.nod(after=-60, top=50).response():
    print(record)

# --- Newly Active Domains (nad) ---
# Previously inactive domains that started resolving.
for record in api.nad(after=-60, top=50).response():
    print(record)

# --- Newly Observed Hostnames (noh) ---
# Hostnames (subdomains) seen for the first time.
for record in api.noh(after=-60, top=50).response():
    print(record)

# --- Domain RDAP (domainrdap) ---
# Changes to domain registration data (registrant, nameservers, etc.).
for record in api.domainrdap(after=-60, top=50).response():
    print(record)

# --- Domain Discovery (domaindiscovery) ---
# Newly registered or re-registered domains from zone files.
for record in api.domaindiscovery(after=-60, top=50).response():
    print(record)

# --- Real-Time Domain Risk (realtime_domain_risk) ---
# Risk scores for newly observed or changed domains.
for record in api.realtime_domain_risk(after=-60, top=50).response():
    print(record)

# --- Domain Hotlist (domainhotlist) ---
# High-risk domains flagged by DomainTools threat intelligence.
for record in api.domainhotlist(after=-60, top=50).response():
    print(record)

# --- IP Hotlist (iphotlist) ---
# High-risk IPs flagged by DomainTools threat intelligence.
for record in api.iphotlist(after=-60, top=50).response():
    print(record)

# --- IP Risk (iprisk) ---
# Risk scores for IPs associated with observed domains.
for record in api.iprisk(after=-60, top=50).response():
    print(record)

# --- Download endpoint (batch S3 files, not a stream) ---
# Returns a list of available batch files rather than streaming live data.
# Omit `after`/`sessionID` — download mode only accepts an optional `limit`.
result = api.nod(endpoint="download", limit=5)
for f in result["files"]:
    print(f["name"], f["url"])
