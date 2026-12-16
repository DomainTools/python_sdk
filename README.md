![domaintools](https://github.com/DomainTools/python_sdk/raw/main/artwork/logo.png)
===================

[![PyPI version](https://badge.fury.io/py/domaintools_python_sdk.svg)](http://badge.fury.io/py/domaintools_python_sdk)
[![CI Status](https://github.com/DomainTools/python_sdk/workflows/DomainTools%20Python%20SDK%20CI%2FCD/badge.svg)](https://github.com/DomainTools/python_sdk/actions)
[![Coverage Status](https://coveralls.io/repos/github/DomainTools/python_sdk/badge.svg?branch=main)](https://coveralls.io/github/DomainTools/python_sdk?branch=main)
[![License](https://img.shields.io/github/license/mashape/apistatus.svg)](https://pypi.python.org/pypi/domaintools_python_sdk/)

DomainTools Official Python SDK

![domaintools Example](https://github.com/DomainTools/python_sdk/raw/main/artwork/example.gif)

The DomainTools Python SDK provides an interface to work with our cybersecurity and related data tools provided by our Iris Investigate™, Iris Enrich™, and Iris Detect™ products. It is actively maintained and may be downloaded via <a href="https://github.com/DomainTools/python_sdk">GitHub</a> or <a href="https://pypi.org/project/domaintools-python-sdk/">PyPI</a>. See the included README file, the examples folder, and API documentation (https://app.swaggerhub.com/apis-docs/DomainToolsLLC/DomainTools_APIs/1.0#) for more info.

Installing the DomainTools API
===================

To install the API run

```bash
pip install domaintools_python_sdk --upgrade
```

Ideally, within a virtual environment.


Using the API
===================

Create a `DTAuth` credential object and pass it to whichever product client(s) you need:

```python
from domaintools import DTAuth, IrisAPI, FeedsAPI, DomainsAPI, DetectAPI, IpsAPI, AccountsAPI

auth = DTAuth(USER_NAME, KEY)

iris    = IrisAPI(auth)
feeds   = FeedsAPI(auth)
domains = DomainsAPI(auth)
detect  = DetectAPI(auth)
ips     = IpsAPI(auth)
accounts = AccountsAPI(auth)
```

Each client exposes the endpoints for that product family:

```python
iris.iris_investigate(domain='domaintools.com')
iris.iris_enrich('domaintools.com')
feeds.nod(after='-60')
domains.domain_profile('domaintools.com')
```

Pass `None` as the username if you are only using header-authenticated endpoints (e.g. RTTF feeds):

```python
from domaintools import DTAuth, FeedsAPI

auth  = DTAuth(None, KEY)
feeds = FeedsAPI(auth)
```

> **Legacy:** The umbrella `API` class is still fully supported. It creates all product clients under the hood and proxies every endpoint method, so existing code requires no changes. See [docs/migration.md](docs/migration.md) for a full upgrade guide from `domaintools_api`.
>
> ```python
> from domaintools import API
>
> api = API(USER_NAME, KEY)
> api.iris_enrich('domaintools.com')
>
> # Product clients are also accessible as named attributes
> api.iris.iris_investigate(domain='domaintools.com')
> api.feeds.nod(after='-60')
> api.domains.domain_profile('domaintools.com')
> api.detect.iris_detect_monitors()
> api.ips.host_domains('8.8.8.8')
> api.accounts.account_information()
> ```

You can get an overview of every endpoint that you can interact with using the builtin help function:

```python
help(api)
```

Or if you know the endpoint you want to use, you can get more information about it:

```python
help(api.iris_investigate)
```

If applicable, native Python looping can be used directly to loop through any results:

```python
for result in api.iris_enrich('domaintools.com'):
    print(result['domain'])
```

You can also use a context manager to ensure processing on the results only occurs if the request is successfully made:

```python
with api.iris_enrich('domaintools.com') as results:
    print(results['results'])
```

For API calls where a single item is expected to be returned, you can directly interact with the result:

```python
profile = api.domain_profile('google.com')
title = profile['website_data']['title']
```

For any API call where a single type of data is expected you can directly cast to the desired type:

```python
float(api.reputation('google.com')) == 0.0
int(api.reputation('google.com')) == 0
```

The entire structure returned from DomainTools can be retrieved by doing `.data()` while just the actionable response information
can be retrieved by doing `.response()`:

```python
api.iris_enrich('domaintools.com').data() == {'response': { ... }}
api.iris_enrich('domaintools.com').response() == { ... }
```

You can get the html, xml, or json version of the response using the `.html`, `.xml`, and `.json` properties. These return a new result object configured for that format — use `str()` to get the raw string:
```python
json_str = str(api.domain_search('google').json)
xml_str  = str(api.domain_search('google').xml)
html_str = str(api.domain_search('google').html)
```

You can also pass `format` directly to any endpoint method. For `xml` and `html` the result is a raw string — use `str(result)` or `result.data()` to access it. Dict-style access (`result["key"]`, iteration) is JSON-only:
```python
result = api.whois('google.com', format='xml')
xml_str = str(result)       # raw XML string
xml_str = result.data()     # same
result['registrant']        # TypeError — use format='json' for key access
```

If any API call is unsuccessful, one of the exceptions defined in `domaintools.exceptions` will be raised:

```python-traceback
api.domain_profile('notvalid').data()


---------------------------------------------------------------------------
BadRequestException                       Traceback (most recent call last)
<ipython-input-3-f9e22e2cf09d> in <module>()
----> 1 api.domain_profile('google').data()

/home/tcrosley/projects/external/python_api/venv/lib/python3.5/site-packages/domaintools-0.0.1-py3.5.egg/domaintools/base_results.py in data(self)
     25                 self.api._request_session = Session()
     26             results = self.api._request_session.get(self.url, params=self.kwargs)
---> 27             self.status = results.status_code
     28             if self.kwargs.get('format', 'json') == 'json':
     29                 self._data = results.json()

/home/tcrosley/projects/external/python_api/venv/lib/python3.5/site-packages/domaintools-0.0.1-py3.5.egg/domaintools/base_results.py in status(self, code)
     44
     45         elif code == 400:
---> 46             raise BadRequestException()
     47         elif code == 403:
     48             raise NotAuthorizedException()

BadRequestException:

```

the exception will contain the status code and the reason for the exception:

```python
try:
    api.domain_profile('notvalid').data()
except Exception as e:
    assert e.code == 400
    assert 'We could not understand your request' in e.reason['error']['message']
```

You can get the status code of a response outside of exception handling by doing `.status`:

```python

api.domain_profile('google.com').status == 200
```

Parsed WHOIS and RDAP
===================

`parsed_whois()` and `parsed_domain_rdap()` return the most recent registration record for a domain, already broken
out into fields. Both return result objects that behave like the standard results (dict access, `.data()`,
`.response()`) and add a `.flattened()` helper:

```python
whois = api.parsed_whois('domaintools.com')
print(whois['parsed_whois']['registrar']['name'])
print(whois['parsed_whois']['created_date'])

rdap = api.parsed_domain_rdap('domaintools.com')
print(rdap['parsed_domain_rdap']['nameservers'])
```

`.flattened()` returns a single-level `OrderedDict`, which is convenient for CSV rows or dataframes:

```python
flat = api.parsed_whois('domaintools.com').flattened()
flat['domain']             # 'domaintools.com'
flat['name_servers']       # 'ns1.example.net | ns2.example.net'  (lists are joined with ' | ')
flat['registrar_name']     # registrar fields are prefixed with 'registrar_'
flat['registrant_email']   # contact fields are prefixed with the contact type

flat = api.parsed_domain_rdap('domaintools.com').flattened()
flat['nameservers']        # 'ns1.example.net | ns2.example.net'
flat['registrar_name']
flat['contact_roles_1']    # RDAP contacts are numbered from 1: contact_<field>_<n>
flat['contact_email_1']
```

`.flattened()` needs a JSON result. Calling it on a `format='xml'` or `format='html'` result raises
`UnsupportedFormatOperation`.

### Domain history with parsed records

`domain_history()` returns the change events for a domain. It supports field filtering, pagination, and embedding the
full parsed WHOIS / RDAP record in each event's `before` / `after` objects:

```python
history = api.domain_history(
    'domaintools.com',
    include_fields='ip,registrar',   # or exclude_fields='all_ssl' (do not combine the two)
    page_size=50,                    # max 100
    offset=0,                        # 0-indexed; increment by page_size for the next page
    parsed_whois=True,               # embed the parsed WHOIS record in before/after
    parsed_domain_rdap=True,         # embed the parsed Domain RDAP record in before/after
)
for change in history:
    print(change)
```

Pass `next=True` to get a `next` URL in the response for cursor-based pagination.

The same options are available on the command line:

```bash
domaintools parsed_whois -q domaintools.com -u $TEST_USER -k $TEST_KEY
domaintools parsed_domain_rdap -q domaintools.com -u $TEST_USER -k $TEST_KEY
domaintools domain_history -q domaintools.com --include-fields ip,registrar --page-size 50 --parsed-whois -u $TEST_USER -k $TEST_KEY
```

IrisQL
===================

IrisQL is a query language for Iris Investigate that lets you express complex, multi-field searches in a single request. Pass the query as a raw string via the `irisql` parameter. The query must begin with `# IrisQL-1.0`.

```python
query = """# IrisQL-1.0
DOMAIN CONTAINS "phishing"
AND
RISK_SCORE GREATER_THAN 85
"""

results = api.iris_investigate(irisql=query)
print(results["results_count"])
for domain in results:
    print(domain["domain"])
```

Pagination parameters (`page_size`, `sort_by`, `position`) are supported alongside IrisQL via `**kwargs`:

```python
results = api.iris_investigate(irisql=query, page_size=50, sort_by="risk_score", position=0)
```

When `irisql` is set, any domain or filter parameters passed alongside it are silently ignored. IrisQL uses header-based authentication (`X-Api-Key`) automatically.

Auto-pagination
===================

`iris_investigate` and the four Iris Detect list methods support auto-pagination. By default they return the first page only (backward-compatible). Pass `all_results=True` to fetch all pages automatically.

```python
# Stream all items across pages — memory-efficient, one page at a time
results = api.iris_investigate("example.com", all_results=True)
for item in results:
    print(item["domain"])

# Or process page by page (useful for batching)
for page in results.iter_pages():
    batch = list(page)
    print(f"got {len(batch)} items")

# Cap pages fetched
results = api.iris_detect_new_domains(monitor_id="abc123", all_results=True, max_pages=5)
print(results.pages_fetched)
```

> **Note**: Use `for item in results:` or `iter_pages()` for pagination. `.response()` only returns the first page and is not page-aware.

See [docs/pagination.md](docs/pagination.md) for the full reference including async support, memory model, CLI flags, and manual pagination loops.

Certificate API
===================

The Certificate API lets you search certificate transparency data using CertsQL queries and retrieve certificate discovery events by hostname, IP, or SHA-256 fingerprint.

```python
from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.certs import CertsAPI

client = CertsAPI(DTAuth(None, "your_api_key"))  # no username needed

# Search — query must begin with '# CertsQL-1.0'
query = "# CertsQL-1.0\nsubject_organization equals \"Example Corp\""
results = client.certificates_search(query)
for cert in results:
    print(cert["sha256"])

# Events by hostname
events = client.certificates_events(hostname="example.com")
for event in events:
    print(event)
```

Also accessible via the umbrella `API` object as `api.certs.certificates_search(...)` or `api.certificates_search(...)`.

See [docs/certs.md](docs/certs.md) for full parameter reference, the complete CertsQL operator list (including `within`, `arc_begins_with`, `contains_ip`, `overlaps_range`, `matches_element`, and part-field dot notation), server-side breaking changes, pagination, and CLI usage.

Using the API Asynchronously
===================

![domaintools Async Example](https://github.com/DomainTools/python_sdk/raw/main/artwork/example_async.gif)

The DomainTools API automatically supports async usage:

```python
search_results = await api.iris_enrich('domaintools.com')
```

There is built-in support for async context managers:

```python
async with api.iris_enrich('domaintools.com') as search_results:
    # do things
```

And direct async for loops:

```python
async for result in api.iris_enrich('domaintools.com'):
    print(result)
```

All async operations can safely be intermixed with non async ones - with optimal performance achieved if the async call is done first:
```python
profile = api.domain_profile('google.com')
await profile
title = profile['website_data']['title']
```

Interacting with the API via the command line client
===================

![domaintools CLI Example](https://github.com/DomainTools/python_sdk/raw/main/artwork/example_cli.gif)

Immediately after installing `domaintools_python_sdk` with pip, a `domaintools` command line client will become available to you:

```bash
domaintools --help
```

To use - simply pass in the api_call you would like to make along with the parameters that it takes and your credentials:

```bash
domaintools iris_investigate --domains domaintools.com -u $TEST_USER -k $TEST_KEY
```

Optionally, you can specify the desired format (html, xml, json, or list) of the results:

```bash
domaintools domain_search google --max_length 10 -u $TEST_USER -k $TEST_KEY -f html
```

IrisQL queries are supported via the `--irisql` flag on `iris_investigate`. The query must begin with `# IrisQL-1.0` on its own line:

```bash
domaintools iris_investigate --irisql $'# IrisQL-1.0\nDOMAIN CONTAINS "phishing"' -u $TEST_USER -k $TEST_KEY
```

Pagination parameters can be passed alongside the IrisQL query:

```bash
domaintools iris_investigate --irisql $'# IrisQL-1.0\nDOMAIN CONTAINS "phishing"' --page-size 50 --sort-by risk_score -u $TEST_USER -k $TEST_KEY
```

To avoid having to type in your API key repeatedly, you can specify them in `~/.dtapi` separated by a new line:

```bash
API_USER
API_KEY
```

Python Version Support Policy
===================

Please see the [supported versions](https://github.com/DomainTools/python_sdk/raw/main/PYTHON_SUPPORT.md) document
for the DomainTools Python support policy.


Authentication
===================

The wrapper supports two authentication modes:

| Mode | How to select | Params sent |
|---|---|---|
| `HEADER` (default) | No kwargs needed | `X-Api-Key` header |
| `HMAC` | `always_sign_api_key=True` | `api_username`, `timestamp`, `signature` as query params |

All product clients default to `HEADER`. To use HMAC pass `always_sign_api_key=True` to `API`, or set `auth_mode=AuthMode.HMAC` on a sub-client directly:

```python
# All clients use HMAC
api = API(USERNAME, KEY, always_sign_api_key=True)

# Single sub-client uses HMAC
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.iris import IrisAPI
iris = IrisAPI(DTAuth(USERNAME, KEY), auth_mode=AuthMode.HMAC)
```


Real-Time Threat Feeds
===================

Real-Time Threat Feeds provide data on the different stages of the domain lifecycle: from first-observed in the wild, to newly re-activated after a period of quiet. Access current feed data in real-time or retrieve historical feed data through separate APIs.

Custom parameters aside from the common `GET` Request parameters:
- `endpoint` (choose either `download` or `feed` API endpoint - default is `feed`)
    ```python
    api = API(USERNAME, KEY)
    api.nod(endpoint="feed", **kwargs)
    ```
- `always_sign_api_key`: set to `True` to use HMAC-SHA256 signed authentication instead of the default header auth. The signing algorithm: `HMAC-SHA256(key, username + timestamp + path)`, with `timestamp` and `signature` sent as query parameters.
    ```python
    api = API(USERNAME, KEY, always_sign_api_key=True)
    api.nod(after="-60")
    # sends: api_username, timestamp, signature — no X-Api-Key header
    ```
- `output_format`: (choose either `csv` or `jsonl` - default is `jsonl`). Cannot be used in `domainrdap` feeds. Additionally, `csv` is not available for `download` endpoints.
    ```python
    api = API(USERNAME, KEY)
    api.nod(output_format="csv", **kwargs)
    ```

The `feed` endpoint streams live NDJSON data. The standard access pattern is to poll as often as every 60 seconds. Specify the range of data you receive in one of two ways:

1. With `sessionID`: Make a call and provide a new `sessionID` parameter of your choosing. The API will return the last hour of data by default.
    - Each subsequent call to the API using your `sessionID` will return all data since the last.
    - Any single request returns a maximum of 10M results. Requests that exceed 10M results will return a HTTP 206 response code; repeat the same request (with the same `sessionID`) to receive the next tranche of data until receiving a HTTP 200 response code.
2. Or, specify the time range in one of two ways:
    - Either an `after=-60` query parameter, where (in this example) -60 indicates the previous 60 seconds.
    - Or `after` and `before` query parameters for a time range, with each parameter accepting an ISO-8601 UTC formatted timestamp (a UTC date and time of the format YYYY-MM-DDThh:mm:ssZ)

The `download` endpoint returns a standard JSON response (not a stream) listing available S3 batch files. Time parameters (`sessionID`, `after`, `before`) are **not** required for download calls.

```python
api = API(USERNAME, KEY)
result = api.nod(endpoint="download", limit=5)
print(result["download_name"])
for f in result["files"]:
    print(f["name"], f["url"])
```

### Feed parameters

The feed methods accept the following parameters, grouped by purpose. Availability depends on the feed (see the notes below the table).

#### Session Management Parameters

- `sessionID`: A custom string used to distinguish between different sessions. Required when using `fromBeginning`.
- `after`: Start of the query window. Either an integer offset relative to now in seconds (e.g. `-60`), or an absolute ISO 8601 UTC datetime (`YYYY-MM-DDTHH:MM:SSZ`).
- `before`: End of the query window (inclusive). Either an integer from `-1` to `-432000` (seconds before now), or an absolute ISO 8601 UTC datetime. The query window covers at most the most recent 5 days; a value older than 5 days returns no records.
- `fromBeginning`: Boolean (`true`/`false`/`1`/`0`, default `false`). Requires a valid `sessionID`. When `true` on the first request of a new session, returns the first hour of data in the time window instead of the last. Using it with an existing `sessionID` returns an HTTP 406; using it without a `sessionID` or with a non-boolean value returns an HTTP 422.

    ```python
    api = API(USERNAME, KEY)
    api.nod(sessionID="my-new-session-id", after=-3600, fromBeginning=True)
    ```

#### Filter Parameters

- `domain`: Filter for an exact domain or a substring contained within a domain by prefixing or suffixing your substring with `*`.
- `overall_min`, `malware_min`, `phishing_min`, `spam_min`, `proximity_min`: Integer risk score thresholds (range `1` to `99`, optional). Available on the `realtime_domain_risk` and `domainhotlist` feeds only. When multiple are supplied they act as a logical AND — a domain must meet ALL specified thresholds to be returned.

    ```python
    api = API(USERNAME, KEY)
    api.domainhotlist(after=-3600, overall_min=70, phishing_min=50)
    ```

- IP feed filters (available on the `iprisk` and `iphotlist` feeds only). All are optional integers/strings and combine as a logical AND:
    - Domain activity & volume: `pdns_resolutions_min`, `bad_pdns_resolutions_min` (positive integers, distinct/bad domains resolving to the IP in the last 24 hours) and `total_domains_max` (positive integer; caps total hosted domains to filter out superhosters like CDNs).
    - Threat intelligence & combined risk percentages: `third_party_threats_min` (positive integer), plus `all_threats_combined_percent_min`, `combined_phishing_percent_min`, `combined_malware_percent_min`, `combined_spam_percent_min` (percentages `0` to `100` of hosted domains confirmed or predicted malicious).
    - Confirmed threat percentages: `all_threats_percent_min`, `percent_phishing_min`, `percent_malware_min`, `percent_spam_min` (percentages `0` to `100` of hosted domains actively confirmed).
    - Infrastructure & geolocation: `asn` (integer, digits only — no `AS` prefix or wildcards), `organization` (exact name, no wildcards) and `country_code` (case-sensitive two-letter code, e.g. `CN`, `US`, `NL`).

    ```python
    api = API(USERNAME, KEY)
    api.iprisk(after=-3600, bad_pdns_resolutions_min=5, total_domains_max=1000, country_code="US")
    ```

#### Result formatting parameters

- `output_format`: `csv` or `jsonl` (default `jsonl`). Not available on the `domainrdap` feed. `csv` is not available for `download` endpoints.
- `headers`: When `csv` output is used, adds a header row to the first line of the response.
- `top`: Positive integer from `1` to `1,000,000,000` limiting the number of results in the response payload. Ignored for the `download` endpoint.

#### Download-only parameters

These parameters are only accepted when `endpoint="download"`. They are ignored for the `feed` endpoint.

- `limit`: Maximum number of files to return in the response.
- `page`: Zero-indexed page of results to return. Available on `realtime_domain_risk`, `domainhotlist`, `iphotlist`, and `iprisk`.
- `prefix`: Filter files by date prefix (e.g. `"2026-08-"`). Available on `realtime_domain_risk`, `domainhotlist`, `iphotlist`, and `iprisk`.

```python
api = API(USERNAME, KEY)
api.iphotlist(endpoint="download", limit=10, page=0, prefix="2026-08-")
```

## Handling iterative response from RTTF endpoints:

Since we may be dealing with large feeds datasets, the python wrapper uses `generator` for efficient memory handling. Therefore, we need to iterate through the `generator` if we're accessing the partial results of the feeds data.

### Single request because the requested data is within the maximum result:
```python
from domaintools import API

api = API(USERNAME, KEY)
results = api.nod(sessionID="my-session-id", after=-60)

for result in results.response() # generator that holds NOD feeds data for the past 60 seconds and is expected to request only once
    # do things to result
```

## Multiple requests because the requested data is more than the maximum result per request:
```python
from domaintools import API

api = API(USERNAME, KEY)
results = api.nod(sessionID="my-session-id", after=-7200)

for partial_result in results.response() # generator that holds NOD feeds data for the past 2 hours and is expected to request multiple times
    # do things to partial_result
```


Running E2E Tests Locally
===================
For now, e2e tests only covers proxy and ssl testing. We are expected to broaden our e2e tests to other scenarios moving forward.
To add more e2e tests, put these in the `../tests/e2e` folder.

## Preparation
- Create virtual environment.
    ```bash
        python3 -m venv venv
    ```

- Activate virtual environment
    ```bash
        source venv/bin/activate
    ```

- Install dependencies (with test extras):
    ```bash
        pip install -e ".[test]"
    ```
    Or without test dependencies:
    ```bash
        pip install -e .
    ```

- Export api credentials to use.
    ```bash
        export TEST_USER=<user-key>
        export TEST_KEY=<api-key>
    ```
- Run unit tests.
    ```bash
        tox -e
    ```

## Run the end-to-end test script
- Before running the test, be sure that docker is running.
- Execute the e2e test script .
    ```bash
        sh tests/e2e/scripts/test_e2e_runner.sh
    ```
