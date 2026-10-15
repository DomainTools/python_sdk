Coding Standard
=========

Any submission to this project should closely follow the [PEP 8](https://www.python.org/dev/peps/pep-0008/) coding guidelines.

## Formatting

This project uses [Black](https://black.readthedocs.io/) for code formatting. All code must be formatted with Black before committing.

Black is configured in `pyproject.toml`:

```toml
[tool.black]
line-length = 110
```

Run Black before committing:

```bash
black domaintools domaintools_async tests
```

Black enforces line length. Do not set a different line length manually — 110 is the project standard.

## Tests

Group related tests into classes with a docstring. Do not use banner-comment dividers.

```python
# Bad
# ---------------------------------------------------------------------------
# apply() — HMAC mode
# ---------------------------------------------------------------------------

def test_apply_hmac_adds_signature_params(...):
    ...

# Good
class TestApplyHMAC:
    """apply() — HMAC mode."""

    def test_adds_signature_params(self, ...):
        ...
```

Method names inside a class can drop the prefix that the class already provides — `test_adds_signature` is clearer than `test_apply_hmac_adds_signature` when the class is `TestApplyHMAC`.
