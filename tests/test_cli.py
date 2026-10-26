"""Tests the CLI interface for DomainTools APIs"""

import pytest
import os
from unittest.mock import patch, MagicMock

from typer.testing import CliRunner

from domaintools.cli import dt_cli
from domaintools._version import current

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

    def test_two_primary_inputs_shows_exclusivity_error(self):
        """Providing --hostname and --ip together surfaces the exclusivity ValueError."""
        result = runner.invoke(
            dt_cli, ["certificates_events", "-u", "x", "-k", "y", "--hostname", "a.com", "--ip", "1.2.3.4"]
        )
        assert "hostname" in result.output or "ip" in result.output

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
