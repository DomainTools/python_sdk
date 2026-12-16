# Migrating to domaintools_python_sdk v1.0.0

## Your existing code still works

All flat method calls from the old `domaintools_api` package are unchanged. No rewrites required.

```python
# domaintools_api style: still works in domaintools_python_sdk
from domaintools import API

api = API('my_user', 'my_key')
api.iris_investigate(domain='example.com')
api.nod(after='-60')
api.domain_profile('domaintools.com')
```

---

## Recommended: direct client instantiation

v1.0.0 promotes instantiating product clients directly with a shared `DTAuth` credential object.
This is the cleaner, more explicit pattern going forward.

```python
from domaintools import DTAuth, IrisAPI, FeedsAPI, DomainsAPI, DetectAPI, IpsAPI, AccountsAPI

auth = DTAuth('my_user', 'my_key')

iris     = IrisAPI(auth)
feeds    = FeedsAPI(auth)
domains  = DomainsAPI(auth)
detect   = DetectAPI(auth)
ips      = IpsAPI(auth)
accounts = AccountsAPI(auth)

iris.iris_investigate(domain='example.com')
feeds.nod(after='-60')
```

Pass `None` as the username for header-authenticated endpoints (e.g. RTTF feeds):

```python
auth  = DTAuth(None, 'my_key')
feeds = FeedsAPI(auth)
for line in feeds.nod(after='-60').response():
    print(line)
```

---

## Namespaced access via API()

If you prefer to keep using the `API` umbrella object, each product client is also accessible
as a named attribute — useful for passing a scoped client to a helper function:

```python
api.iris.iris_investigate(domain='example.com')
api.feeds.nod(after='-60')
api.domains.domain_profile('domaintools.com')
api.detect.iris_detect_monitors()
api.ips.host_domains('8.8.8.8')
api.accounts.account_information()
```

---

## Breaking changes

### Package name

```bash
# Remove the old package
pip uninstall domaintools_api

# Install the new one
pip install domaintools_python_sdk --upgrade
```

### `api.iris()` has been removed

`api.iris()`, `api.iris.iris()`, and the `domaintools iris` CLI command no longer exist.
Use `iris_investigate` or `iris_enrich` instead.

```python
# Replace this
api.iris(domain='example.com')

# With one of these
api.iris_investigate(domain='example.com')
api.iris_enrich('example.com')
```

---

## Auth flags are unchanged

The `always_sign_api_key` and `header_authentication` constructor arguments behave
identically to the old package.

```python
API('my_user', 'my_key', always_sign_api_key=True)   # HMAC for all clients
API('my_user', 'my_key', header_authentication=True)  # HEADER for all clients
```

For per-client auth mode control using the new pattern:

```python
from domaintools import DTAuth, FeedsAPI
from domaintools import AuthMode

auth  = DTAuth('my_user', 'my_key')
feeds = FeedsAPI(auth, auth_mode=AuthMode.HMAC)
```
