import json
import pytest

from datetime import date, datetime, timedelta

from tests.responses import iris_investigate_data
from tests.responses.expected_data import prune_domaintools_expected
from tests.settings import utils
from domaintools.utils import to_date_string


def test_get_domain_age():
    create_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    result = utils.get_domain_age(create_date)
    assert result == 1


def test_get_threat_component():
    threat_components = [
        {"name": "threat_profile_malware", "risk_score": 31},
        {"name": "threat_profile_spam", "risk_score": 73, "threats": ["spam"]},
    ]
    result = utils.get_threat_component(threat_components, "threat_profile_malware")
    assert result.get("risk_score") == 31


def test_investigate_average_risk_score():
    domains = [{"domain_risk": {"risk_score": 25}}, {"domain_risk": {"risk_score": 27}}]
    result = utils.get_average_risk_score(domains)
    assert result == 26

    domains = [{"domain_risk": {"risk_score": 25}}, {}]
    result = utils.get_average_risk_score(domains)
    assert result == 25

    domains = []
    result = utils.get_average_risk_score(domains)
    assert result == None


def test_detect_average_risk_score():
    domains = [{"risk_score": 25}, {"risk_score": 27}]
    result = utils.get_average_risk_score(domains)
    assert result == 26

    domains = [{"risk_score": 25}, {"risk_score": None}]
    result = utils.get_average_risk_score(domains)
    assert result == 25

    domains = []
    result = utils.get_average_risk_score(domains)
    assert result == None


def test_investigate_average_age():
    two_days_ago = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
    five_days_ago = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")

    domains = [{"create_date": {"value": two_days_ago}}, {"create_date": {"value": five_days_ago}}]
    result = utils.get_average_age(domains)
    assert result == 3

    domains = [{"create_date": {"value": two_days_ago}}, {}]
    result = utils.get_average_age(domains)
    assert result == 2

    domains = [{"create_date": {"value": two_days_ago}}, {"create_date": {"value": ""}}]
    result = utils.get_average_age(domains)
    assert result == 2

    domains = []
    result = utils.get_average_age(domains)
    assert result == None


def test_detect_average_age():
    two_days_ago = int((datetime.now() - timedelta(days=2)).strftime("%Y%m%d"))
    five_days_ago = int((datetime.now() - timedelta(days=5)).strftime("%Y%m%d"))
    domains = [{"create_date": two_days_ago}, {"create_date": five_days_ago}]
    result = utils.get_average_age(domains)
    assert result == 3

    domains = [{"create_date": two_days_ago}, {"create_date": None}]
    result = utils.get_average_age(domains)
    assert result == 2

    domains = []
    result = utils.get_average_risk_score(domains)
    assert result == None


def test_data_prune():
    data = iris_investigate_data.domaintools()
    utils.prune_data(data)
    assert data == prune_domaintools_expected()


def test_find_emails():
    emails = utils.find_emails(json.dumps(iris_investigate_data.domaintools()))
    assert emails == {"abuse@enom.com", "hostmaster@nsone.net"}


def test_find_ips():
    ips = utils.find_ips(json.dumps(iris_investigate_data.domaintools()))
    assert ips == {
        "142.250.115.26",
        "142.250.141.27",
        "198.51.44.4",
        "198.51.44.68",
        "198.51.45.4",
        "198.51.45.68",
        "199.30.228.112",
        "64.233.171.26",
        "74.125.142.26",
    }


def test_get_pivots():
    pivots = utils.get_pivots(iris_investigate_data.domaintools().get("results"), "")
    assert pivots == [
        ["IP ADDRESS", ("199.30.228.112", 4)],
        ["IP ASN", (17318, 111)],
        ["IP ISP", ("DomainTools LLC", 222)],
    ]


def test_validate_feeds_parameters_should_raise_error_if_no_required_params():
    with pytest.raises(ValueError) as excinfo:
        utils.validate_feeds_parameters({"endpoint": "feed"})

    assert str(excinfo.value) == "sessionID or after or before must be provided"


def test_validate_feeds_parameters_download_does_not_require_time_params():
    # download endpoint should not require sessionID / after / before
    utils.validate_feeds_parameters({"endpoint": "download"})


def test_validate_feeds_parameters_download_still_rejects_csv_format():
    with pytest.raises(ValueError) as excinfo:
        utils.validate_feeds_parameters({"endpoint": "download", "output_format": "csv"})

    assert str(excinfo.value) == "csv format is not available in download API."


def test_validate_feeds_parameters_should_raise_error_if_asked_csv_format_for_download_api(test_feeds_params):
    with pytest.raises(ValueError) as excinfo:
        utils.validate_feeds_parameters(test_feeds_params)

    assert str(excinfo.value) == "csv format is not available in download API."


class TestToDateString:
    """to_date_string() coerces date-like objects to YYYY-MM-DD and passes other values through unchanged."""

    def test_date_object_formatted(self):
        """A date object is returned as a YYYY-MM-DD string."""
        assert to_date_string(date(2024, 1, 2)) == "2024-01-02"

    def test_datetime_truncated_to_date(self):
        """A datetime object is truncated to its date part as a YYYY-MM-DD string."""
        assert to_date_string(datetime(2024, 1, 2, 15, 30)) == "2024-01-02"

    def test_string_passed_through(self):
        """A string value is returned unchanged."""
        assert to_date_string("2024-01-02") == "2024-01-02"

    def test_none_passed_through(self):
        """None is returned unchanged."""
        assert to_date_string(None) is None

    def test_dict_passed_through(self):
        """A dict is returned unchanged (no strftime attribute)."""
        d = {"year": 2024}
        assert to_date_string(d) is d


class TestValidateDomainOrIp:
    """validate_domain_or_ip rejects URL-structured inputs and accepts bare domains/IPs."""

    def test_accepts_fqdn(self):
        assert utils.validate_domain_or_ip("example.com") == "example.com"

    def test_accepts_subdomain(self):
        assert utils.validate_domain_or_ip("sub.example.com") == "sub.example.com"

    def test_accepts_ipv4(self):
        assert utils.validate_domain_or_ip("1.2.3.4") == "1.2.3.4"

    def test_accepts_ipv6(self):
        assert utils.validate_domain_or_ip("::1") == "::1"

    def test_rejects_url_scheme(self):
        with pytest.raises(ValueError, match="URL"):
            utils.validate_domain_or_ip("https://example.com")

    def test_rejects_path_traversal(self):
        with pytest.raises(ValueError, match="path separator"):
            utils.validate_domain_or_ip("../admin")

    def test_rejects_embedded_path(self):
        with pytest.raises(ValueError, match="path separator"):
            utils.validate_domain_or_ip("example.com/path")

    def test_rejects_query_string(self):
        with pytest.raises(ValueError, match="URL structural"):
            utils.validate_domain_or_ip("example.com?foo=bar")

    def test_rejects_fragment(self):
        with pytest.raises(ValueError, match="URL structural"):
            utils.validate_domain_or_ip("example.com#section")

    def test_rejects_userinfo(self):
        with pytest.raises(ValueError, match="URL structural"):
            utils.validate_domain_or_ip("user@example.com")

    def test_rejects_empty_string(self):
        with pytest.raises(ValueError, match="must not be empty"):
            utils.validate_domain_or_ip("")

    def test_rejects_full_url_with_path_and_query(self):
        with pytest.raises(ValueError, match="URL"):
            utils.validate_domain_or_ip("https://example.com/../../v1/account?x=1")
