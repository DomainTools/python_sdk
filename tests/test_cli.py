"""Tests the CLI interface for DomainTools APIs"""

import pytest
import os
from unittest.mock import patch, MagicMock

from domaintools.exceptions import BadRequestException

from typer.testing import CliRunner

import domaintools
from domaintools.cli import dt_cli

current = domaintools.__version__

runner = CliRunner()


def test_match_cli_version():
    result = runner.invoke(dt_cli, ["--version"])

    expected_res = f"DomainTools CLI API Client {current}"
    assert expected_res == result.stdout.strip()


def test_valid_command():
    user = os.environ.get("TEST_USER", "test")
    key = os.environ.get("TEST_KEY", "key")
    result = runner.invoke(dt_cli, ["account_information", "--help"])
    assert "Provides a snapshot of your accounts current API usage." in result.stdout


def test_invalid_command():
    result = runner.invoke(dt_cli, ["test_invalid_command"])
    assert "No such command 'test_invalid_command'." in result.output


def test_no_creds_file_not_found():
    result = runner.invoke(dt_cli, ["iris_investigate", "--domain", "domaintools.com"])
    assert "No such file or directory" in result.stdout


def test_iris_investigate_irisql_flag_accepted():
    result = runner.invoke(
        dt_cli, ["iris_investigate", "--irisql", '# IrisQL-1.0\nDOMAIN CONTAINS "phishing"', "--help"]
    )
    assert "--irisql" in result.stdout


class TestCertsSearchCLI:
    def test_help_contains_query_string_flag(self):
        """Help output lists --query-string and the CertsQL requirement."""
        result = runner.invoke(dt_cli, ["certificates_search", "--help"])
        assert "--query-string" in result.stdout
        assert result.exit_code == 0

    def test_help_contains_description(self):
        """Help output contains the registered help text for the command."""
        result = runner.invoke(dt_cli, ["certificates_search", "--help"])
        assert "CertsQL" in result.stdout

    def test_missing_query_string_gives_error(self):
        """Omitting --query-string causes a non-zero exit with a 'Missing option' message."""
        result = runner.invoke(dt_cli, ["certificates_search", "-u", "x", "-k", "y"])
        assert result.exit_code != 0
        assert "Missing option" in result.output or "missing" in result.output.lower()

    def test_forwarding_with_literal_backslash_n_in_query(self):
        """Literal backslash-n after the CertsQL header is replaced with a real newline before forwarding."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                [
                    "certificates_search",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "-q",
                    "# CertsQL-1.0\\nfoo",
                    "--select",
                    "a,b",
                    "--sort",
                    "f:desc",
                ],
            )

            mock_api.return_value.certificates_search.assert_called_once_with(
                query_string="# CertsQL-1.0\nfoo",
                select="a,b",
                sort="f:desc",
                limit=None,
                cursor=None,
            )

    def test_forwarding_with_real_newline_in_query(self):
        """A query string that already contains a real newline is forwarded unchanged."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", "# CertsQL-1.0\nfoo"],
            )

            mock_api.return_value.certificates_search.assert_called_once_with(
                query_string="# CertsQL-1.0\nfoo",
                select=None,
                sort=None,
                limit=None,
                cursor=None,
            )

    def test_api_constructed_with_auth_pinning_flags(self):
        """API is constructed with always_sign_api_key=False and header_authentication=False (CLI defaults)."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", "# CertsQL-1.0\nfoo"],
            )

            call_kwargs = mock_api.call_args[1]
            assert call_kwargs["always_sign_api_key"] is False
            assert call_kwargs["header_authentication"] is False

    def test_format_table_accepted(self):
        """--format table is a valid format for certificates_search and does not raise BadParameter."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": [], "total": {"value": 0, "relation": "eq"}}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                [
                    "certificates_search",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "-q",
                    "# CertsQL-1.0\nfoo",
                    "--format",
                    "table",
                ],
            )

            assert result.exit_code == 0, result.output
            assert "Invalid value" not in result.output

    def test_format_table_renders_all_columns(self):
        """--format table renders all 5 column headers when all fields are present in hits."""
        hit = {
            "sha256": "abc123def456" * 5,
            "subject_common_name": "example.com",
            "issuer_organization": "Example CA",
            "validity_not_after": "2027-01-01T00:00:00Z",
            "is_self_signed": False,
        }
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": [hit], "total": {"value": 1, "relation": "eq"}}
            mock_results.__iter__ = MagicMock(return_value=iter([hit]))
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                [
                    "certificates_search",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "-q",
                    "# CertsQL-1.0\nfoo",
                    "--format",
                    "table",
                ],
            )

            assert result.exit_code == 0, result.output
            for col in ("SHA-256", "Subject CN", "Issuer Org / CN", "Expires", "Self-Signed"):
                assert col in result.output, f"Expected column {col!r} in table output"

    def test_format_table_adaptive_columns(self):
        """--format table omits columns whose fields are absent from the hit (--select behaviour)."""
        hit = {
            "sha256": "abc123def456" * 5,
            "validity_not_after": "2027-01-01T00:00:00Z",
        }
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": [hit], "total": {"value": 1, "relation": "eq"}}
            mock_results.__iter__ = MagicMock(return_value=iter([hit]))
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                [
                    "certificates_search",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "-q",
                    "# CertsQL-1.0\nfoo",
                    "--format",
                    "table",
                ],
            )

            assert result.exit_code == 0, result.output
            assert "SHA-256" in result.output
            assert "Expires" in result.output
            for col in ("Subject CN", "Issuer Org / CN", "Self-Signed"):
                assert col not in result.output, f"Column {col!r} should be absent when field is missing"

    def test_format_list_renders_individual_hits(self):
        """--format list outputs each hit as a separate JSON block, not the full envelope."""
        hit = {"sha256": "abc123", "subject_common_name": "example.com"}
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": [hit], "total": {"value": 1, "relation": "eq"}}
            mock_results.__iter__ = MagicMock(return_value=iter([hit]))
            mock_results.as_list.return_value = (
                '{\n    "sha256": "abc123",\n    "subject_common_name": "example.com"\n}'
            )
            mock_api.return_value.certificates_search.return_value = mock_results

            result = runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", "# CertsQL-1.0\nfoo", "--format", "list"],
            )

            assert result.exit_code == 0, result.output
            mock_results.as_list.assert_called_once()
            assert '"sha256"' in result.output

    def test_format_invalid_still_rejected(self):
        """An unrecognised format value still raises BadParameter for certificates_search."""
        for fmt in ("csv", "xml", "html"):
            result = runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", "# CertsQL-1.0\nfoo", "--format", fmt],
            )
            assert result.exit_code != 0, f"Expected non-zero exit for --format {fmt}"
            assert "Invalid value" in result.output


class TestCertsEventsCLI:
    def test_help_contains_primary_input_flags(self):
        """Help output lists --sha256, --hostname, --ip, and --ctl."""
        result = runner.invoke(dt_cli, ["certificates_events", "--help"])
        assert "--sha256" in result.stdout
        assert "--hostname" in result.stdout
        assert "--ip" in result.stdout
        assert "--ctl" in result.stdout
        assert result.exit_code == 0

    def test_no_primary_input_shows_value_error(self):
        """Running with -u/-k but no primary input surfaces the SDK ValueError to stdout."""
        result = runner.invoke(dt_cli, ["certificates_events", "-u", "x", "-k", "y"])
        assert "sha256" in result.output or "hostname" in result.output or "ip" in result.output

    def test_ctl_without_sha256_shows_error(self):
        """Using --ctl without --sha256 surfaces the requires-sha256 ValueError."""
        result = runner.invoke(dt_cli, ["certificates_events", "-u", "x", "-k", "y", "--ctl"])
        assert "sha256" in result.output

    def test_sha256_colon_stripping(self):
        """Colons in --sha256 are stripped before forwarding to the SDK."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"events": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_events.return_value = mock_results

            runner.invoke(
                dt_cli,
                ["certificates_events", "-u", "x", "-k", "y", "--sha256", "AA:BB", "--limit", "10"],
            )

            mock_api.return_value.certificates_events.assert_called_once_with(
                sha256="AABB",
                hostname=None,
                ip=None,
                ctl=False,
                limit=10,
                cursor=None,
            )

    def test_ctl_flag_forwarded(self):
        """--ctl flag is forwarded as True when present."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"ctl_events": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_events.return_value = mock_results

            runner.invoke(
                dt_cli,
                ["certificates_events", "-u", "x", "-k", "y", "--ctl", "--sha256", "abc123"],
            )

            mock_api.return_value.certificates_events.assert_called_once_with(
                sha256="abc123",
                hostname=None,
                ip=None,
                ctl=True,
                limit=None,
                cursor=None,
            )

    def test_extra_args_bool_coercion(self):
        """Extra args with 'TRUE'/'FALSE' strings are coerced to Python bool before forwarding."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"events": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_events.return_value = mock_results

            runner.invoke(
                dt_cli,
                [
                    "certificates_events",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "--ip",
                    "1.2.3.4",
                    "--domain",
                    "example.com",
                    "--include-subdomains",
                    "TRUE",
                ],
            )

            call_kwargs = mock_api.return_value.certificates_events.call_args[1]
            assert call_kwargs["ip"] == "1.2.3.4"
            assert call_kwargs["domain"] == "example.com"
            assert call_kwargs["include_subdomains"] is True

    def test_api_constructed_with_auth_pinning_flags(self):
        """API is constructed with always_sign_api_key=False and header_authentication=False (CLI defaults)."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"ctl_events": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_events.return_value = mock_results

            runner.invoke(
                dt_cli,
                ["certificates_events", "-u", "x", "-k", "y", "--ctl", "--sha256", "abc123"],
            )

            call_kwargs = mock_api.call_args[1]
            assert call_kwargs["always_sign_api_key"] is False
            assert call_kwargs["header_authentication"] is False


class TestCertsSearchNewlineNormalization:
    def test_multiline_literal_backslash_n_all_converted(self):
        """All literal backslash-n sequences are replaced with real newlines when the header uses literal backslash-n and no real newline is present."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            runner.invoke(
                dt_cli,
                [
                    "certificates_search",
                    "-u",
                    "x",
                    "-k",
                    "y",
                    "-q",
                    "# CertsQL-1.0\\na equals 1\\nAND\\nb equals 2",
                ],
            )

            mock_api.return_value.certificates_search.assert_called_once_with(
                query_string="# CertsQL-1.0\na equals 1\nAND\nb equals 2",
                select=None,
                sort=None,
                limit=None,
                cursor=None,
            )

    def test_real_newline_present_string_forwarded_unchanged(self):
        """A query string that already contains a real newline is forwarded unchanged even if it also has literal backslash-n sequences."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            original = "# CertsQL-1.0\na equals 1\\nAND\\nb equals 2"
            runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", original],
            )

            mock_api.return_value.certificates_search.assert_called_once_with(
                query_string=original,
                select=None,
                sort=None,
                limit=None,
                cursor=None,
            )

    def test_no_header_literal_string_forwarded_unchanged(self):
        """A query string starting with the header followed by a real newline (not literal backslash-n) is forwarded unchanged."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_results = MagicMock()
            mock_results.data.return_value = {"hits": []}
            mock_results.__iter__ = MagicMock(return_value=iter([]))
            mock_api.return_value.certificates_search.return_value = mock_results

            original = "# CertsQL-1.0\na equals 1"
            runner.invoke(
                dt_cli,
                ["certificates_search", "-u", "x", "-k", "y", "-q", original],
            )

            mock_api.return_value.certificates_search.assert_called_once_with(
                query_string=original,
                select=None,
                sort=None,
                limit=None,
                cursor=None,
            )


class TestCertsEventsErrorRendering:
    def test_plain_string_error_message_displayed(self):
        """A BadRequestException with a plain string under 'error' shows the message text in CLI output."""
        with patch("domaintools.cli.api.API") as mock_api:
            mock_api.return_value.certificates_events.side_effect = BadRequestException(
                400, {"error": "time window must not exceed 366 days"}
            )

            result = runner.invoke(
                dt_cli,
                ["certificates_events", "-u", "x", "-k", "y", "--hostname", "example.com"],
            )

            assert "time window must not exceed 366 days" in result.output
