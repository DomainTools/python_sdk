import sys
import typer

from domaintools.cli.main import dt_cli
from domaintools.cli.api import DTCLICommand
from domaintools.cli.utils import (
    get_cli_helptext_by_name,
    remove_special_char_in_string,
)
from domaintools.cli import constants as c


def _validate_certs_search_format(value: str) -> str:
    VALID = ("json", "list", "table")
    if value not in VALID:
        raise typer.BadParameter(f"{value} is not in available formats: {VALID}")
    return value


def _validate_certs_events_format(value: str) -> str:
    VALID = ("json", "list")
    if value not in VALID:
        raise typer.BadParameter(f"{value} is not in available formats: {VALID}")
    return value


def _coerce_bool_args(d: dict) -> dict:
    """Convert 'true'/'false' string values (case-insensitive) to Python bool."""
    result = {}
    for k, v in d.items():
        if isinstance(v, str) and v.lower() == "true":
            result[k] = True
        elif isinstance(v, str) and v.lower() == "false":
            result[k] = False
        else:
            result[k] = v
    return result


@dt_cli.command(
    name=c.CERTS_SEARCH,
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
    help=get_cli_helptext_by_name(command_name=c.CERTS_SEARCH),
)
def certificates_search(
    ctx: typer.Context,
    query_string: str = typer.Option(
        ...,
        "-q",
        "--query-string",
        help="CertsQL query string (must begin with '# CertsQL-1.0'). Use $'...' quoting or literal \\n for a newline after the header.",
    ),
    select: str = typer.Option(
        None, "--select", help="Comma-separated field names to include in the response."
    ),
    sort: str = typer.Option(
        None, "--sort", help="Sort fields, e.g. 'validity_not_before:desc,sha256'. Forwarded raw to the SDK."
    ),
    limit: int = typer.Option(None, "--limit", help="Maximum number of results to return (1-500)."),
    cursor: str = typer.Option(None, "--cursor", help="Opaque pagination cursor from a previous response."),
    user: str = typer.Option(None, "-u", "--user", help="DomainTools API Username."),
    key: str = typer.Option(None, "-k", "--key", help="DomainTools API key"),
    creds_file: str = typer.Option(
        "~/.dtapi",
        "-c",
        "--credfile",
        help="Optional file with API username and API key, one per line.",
    ),
    rate_limit: bool = typer.Option(
        False,
        "-l",
        "--rate-limit",
        help="Rate limit API calls against the API based on per minute limits.",
    ),
    format: str = typer.Option(
        "json",
        "-f",
        "--format",
        help="Output format in {'json', 'list', 'table'}",
        callback=_validate_certs_search_format,
    ),
    out_file: typer.FileTextWrite = typer.Option(
        sys.stdout, "-o", "--out-file", help="Output file (defaults to stdout)"
    ),
    no_verify_ssl: bool = typer.Option(
        False,
        "--no-verify-ssl",
        help="Skip verification of SSL certificate when making HTTPs API calls",
    ),
):
    # Replace a leading literal backslash-n (from shell quoting) with a real newline,
    # but only when the string starts with the header and has no real newline yet.
    if query_string.startswith("# CertsQL-1.0\\n") and "\n" not in query_string:
        query_string = query_string.replace("# CertsQL-1.0\\n", "# CertsQL-1.0\n", 1)

    ctx.params["query_string"] = query_string

    extra_args = ctx.args.copy()
    kwargs = _coerce_bool_args(DTCLICommand.args_to_dict(*extra_args))

    DTCLICommand.run(name=c.CERTS_SEARCH, params=ctx.params, **kwargs)


@dt_cli.command(
    name=c.CERTS_EVENTS,
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
    help=get_cli_helptext_by_name(command_name=c.CERTS_EVENTS),
)
def certificates_events(
    ctx: typer.Context,
    sha256: str = typer.Option(
        None, "--sha256", help="SHA-256 certificate fingerprint. Colons are stripped automatically."
    ),
    hostname: str = typer.Option(None, "--hostname", help="Hostname to query events for."),
    ip: str = typer.Option(None, "--ip", help="IP address to query events for."),
    ctl: bool = typer.Option(False, "--ctl", help="Route to the CTL sub-endpoint (requires --sha256)."),
    limit: int = typer.Option(None, "--limit", help="Maximum number of results to return (1-10,000)."),
    cursor: str = typer.Option(None, "--cursor", help="Opaque pagination cursor from a previous response."),
    user: str = typer.Option(None, "-u", "--user", help="DomainTools API Username."),
    key: str = typer.Option(None, "-k", "--key", help="DomainTools API key"),
    creds_file: str = typer.Option(
        "~/.dtapi",
        "-c",
        "--credfile",
        help="Optional file with API username and API key, one per line.",
    ),
    rate_limit: bool = typer.Option(
        False,
        "-l",
        "--rate-limit",
        help="Rate limit API calls against the API based on per minute limits.",
    ),
    format: str = typer.Option(
        "json",
        "-f",
        "--format",
        help="Output format in {'json', 'list'}",
        callback=_validate_certs_events_format,
    ),
    out_file: typer.FileTextWrite = typer.Option(
        sys.stdout, "-o", "--out-file", help="Output file (defaults to stdout)"
    ),
    no_verify_ssl: bool = typer.Option(
        False,
        "--no-verify-ssl",
        help="Skip verification of SSL certificate when making HTTPs API calls",
    ),
):
    # Strip colons from sha256 (mirrors ssl_hash handling in iris.py).
    if ctx.params.get("sha256") is not None:
        ctx.params["sha256"] = remove_special_char_in_string(ctx.params["sha256"], special_char=":")

    extra_args = ctx.args.copy()
    kwargs = _coerce_bool_args(DTCLICommand.args_to_dict(*extra_args))

    DTCLICommand.run(name=c.CERTS_EVENTS, params=ctx.params, **kwargs)


__all__ = ["certificates_search", "certificates_events"]
