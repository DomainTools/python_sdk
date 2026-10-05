"""Bulk-enrich a list of domains and write the results to a CSV file.

Reads newline-delimited URLs/FQDNs/domains from an input text file, calls the
DomainTools Iris Enrich API in batches, and writes a CSV with "Domain" and
"Risk Score" columns.

Requirements:
    1) tldextract: https://pypi.org/project/tldextract/
    2) domaintools python wrapper: https://pypi.org/project/domaintools/
    3) DT credentials set as OS environment variables, e.g. "export DT_USERNAME=foo"

Provided as a proof-of-concept example with no warranty implied.
"""


import os
import csv
import domaintools
import tldextract
from datetime import datetime

api = domaintools.API(os.getenv('DT_USERNAME'), os.getenv('DT_KEY'))

input_file = "domains.txt"
batch_size = 100  # batch 100 at a time to maximize api limits

with open(input_file) as f:
    fqdns = f.read().splitlines()

#use tldextract to ensure each domain passed in is a SLD.TLD, not a FQDN
domains = []
for fqdn in fqdns:
    extracteddomain = tldextract.extract(fqdn)
    tld = extracteddomain.suffix
    sld = extracteddomain.domain
    if tld > '':
        domains.append("%s.%s" % (sld, tld))

run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

for batch_num, i in enumerate(range(0, len(domains), batch_size), start=1):
    batch = domains[i:i + batch_size]
    output_file = f"bulk_enrichment_output_{run_timestamp}_{batch_num}.csv"

    result = api.iris_enrich_cli(batch)
    with open(output_file, "w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["Domain", "Risk Score"])
        for r in result:
            domain = r.get("domain", "")
            risk_score = r.get("domain_risk", {}).get("risk_score")
            writer.writerow([domain, risk_score if risk_score is not None else "N/A"])
