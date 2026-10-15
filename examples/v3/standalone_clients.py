"""v3: Standalone client construction.

In v3 you can instantiate individual product clients directly, sharing a single
DTAuth object across them.  Useful when you only need one product, or when you
want to mix auth modes (e.g. HMAC for feeds, default HMAC for standard APIs).

username is optional — pass None if you are only using HEADER-auth endpoints
(e.g. RTTF feeds).  Attempting HMAC or PLAIN_KEY without a username raises ValueError.
"""
import os
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.domains import DomainsAPI
from domaintools.clients.feeds import FeedsAPI
from domaintools.clients.iris import IrisAPI

# --- Full credentials (standard + feeds) ---
auth = DTAuth(os.environ["DT_USER"], os.environ["DT_KEY"])

domains = DomainsAPI(auth, rate_limit=False)
result = domains.domain_profile("domaintools.com").data()
print(result)

iris = IrisAPI(auth, rate_limit=False)
result = iris.iris_investigate(domain="domaintools.com").data()
print(result)

# --- Key-only (feeds via HEADER auth — no username needed) ---
feeds_auth = DTAuth(None, os.environ["DT_KEY"])
feeds = FeedsAPI(feeds_auth, rate_limit=False)

for line in feeds.nod(after="-60", top=5).response():
    print(line)

# Opt into HMAC for feeds if you prefer signed requests (username required)
feeds_hmac = FeedsAPI(auth, auth_mode=AuthMode.HMAC, rate_limit=False)
for line in feeds_hmac.nod(after="-60", top=5).response():
    print(line)
