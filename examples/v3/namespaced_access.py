"""v3: Namespaced client access.

Each product family lives on a dedicated client attribute of the API umbrella.
Use namespaced access to scope calls to a specific product or to pass a single
client to a helper function without exposing the full API object.
"""
import os
from domaintools import API

api = API(os.environ["DT_USER"], os.environ["DT_KEY"])

# Iris
result = api.iris.iris_investigate(domain="domaintools.com").data()
print(result)

result = api.iris.iris_enrich("domaintools.com").data()
print(result)

# Domains
result = api.domains.domain_profile("domaintools.com").data()
print(result)

result = api.domains.whois("domaintools.com").data()
print(result)

# Feeds
for line in api.feeds.nod(after="-60", top=5).response():
    print(line)

# Iris Detect
monitors = api.detect.iris_detect_monitors().data()
print(monitors)

# IPs
result = api.ips.host_domains("8.8.8.8").data()
print(result)

# Accounts
result = api.accounts.account_information().data()
print(result)


# Passing a single client to a helper
def enrich_domains(iris_client, domains):
    return iris_client.iris_enrich(*domains).data()


print(enrich_domains(api.iris, ["google.com", "domaintools.com"]))
