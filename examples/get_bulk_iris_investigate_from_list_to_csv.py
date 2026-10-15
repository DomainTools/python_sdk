"""Investigate a large list of domains in batches and write the results to CSV files.

Reads newline-delimited domains from an input text file, calls the DomainTools
Iris Investigate API in batches (the API accepts up to 100 domains per request),
and writes one CSV per batch with "Domain" and "Risk Score" columns.

Example: feed it a list of 1,000 domains and it will issue 10 Iris Investigate
queries of 100 domains each, writing 10 output CSV files.

Requirements:
    1) tldextract: https://pypi.org/project/tldextract/
    2) domaintools python wrapper: https://pypi.org/project/domaintools/
    3) DT credentials set as OS environment variables, e.g. "export DT_USERNAME=foo"

"""

import os
import csv
import domaintools
import tldextract
from datetime import datetime
from domaintools.utils import chunk_list

api = domaintools.API(os.getenv('DT_USER'), os.getenv('DT_KEY'))

input_file = "domains.txt"
batch_size = 100  # Iris Investigate accepts up to 100 domains per request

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
total_batches = -(-len(domains) // batch_size)  # ceil division

for batch_num, batch in enumerate(chunk_list(domains, batch_size), start=1):
    output_file = f"iris_investigate_output_{run_timestamp}_{batch_num}.csv"
    print(f"Processing batch {batch_num}/{total_batches} ({len(batch)} domains) -> {output_file}")

    result = api.iris_investigate(domains=batch)
    with open(output_file, "w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["Domain", "Risk Score"])
        row_count = 0
        for r in result:
            # Other fields available on each record (r): whois_url, active, tld, website_response,
            # data_updated_timestamp, tags, alexa, popularity_rank, adsense, google_analytics,
            # create_date, expiration_date, registrant_name, registrant_org, registrar,
            # registrar_status, admin_contact/billing_contact/registrant_contact/technical_contact,
            # email_domain, soa_email, ssl_email, additional_whois_email, ip, mx, name_server,
            # redirect, redirect_domain, spf_info, ssl_info
            domain = r.get("domain", "")
            risk_score = r.get("domain_risk", {}).get("risk_score")
            writer.writerow([domain, risk_score if risk_score is not None else "N/A"])
            row_count += 1
    print(f"  Batch {batch_num}/{total_batches} done: {row_count} rows written to {output_file}")
