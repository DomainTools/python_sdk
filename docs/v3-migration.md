# Migrating to v3

## Your existing code still works

All v2 flat method calls are unchanged. No rewrites required.

```python
# v2: still works in v3
api = API('my_user', 'my_key')
api.iris_investigate(domain='example.com')
api.nod(after='-60')
api.domain_profile('domaintools.com')
```

---

## What's new

### Namespaced client access

Each product family is now accessible as a named attribute on `API`. Useful when you want to
scope imports or pass a single client to a function instead of the full API object.

```python
api.iris.iris_investigate(domain='example.com')
api.feeds.nod(after='-60')
api.domains.domain_profile('domaintools.com')
api.detect.iris_detect_monitors()
api.ips.host_domains('8.8.8.8')
api.accounts.account_information()
```

### Standalone client construction

You can instantiate individual product clients directly by passing a `DTAuth` object.
Useful for feeds-only integrations, dependency injection, or mixing auth modes.

```python
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.feeds import FeedsAPI
from domaintools.clients.iris import IrisAPI

auth = DTAuth('my_user', 'my_key')

iris  = IrisAPI(auth)
feeds = FeedsAPI(auth)                              # HEADER auth (default)
feeds = FeedsAPI(auth, auth_mode=AuthMode.HMAC)     # opt into HMAC signing
```

### Optional username

`username` is now `Optional` in both `DTAuth` and `API`. Pass `None` if you are using
HEADER-authenticated endpoints (RTTF feeds) and do not have a username. Attempting HMAC
or PLAIN_KEY authentication without a username raises a `ValueError`.

```python
# Feeds-only setup, no username needed
auth  = DTAuth(None, 'my_key')
feeds = FeedsAPI(auth)
for line in feeds.nod(after='-60').response():
    print(line)
```

---

## Breaking changes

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
identically to v2.

```python
API('my_user', 'my_key', always_sign_api_key=True)   # HMAC for all clients
API('my_user', 'my_key', header_authentication=True)  # HEADER for all clients
```
