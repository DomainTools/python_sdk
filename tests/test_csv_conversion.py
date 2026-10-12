import csv
import io

from examples.csv_conversion import flatten_result, results_to_csv
from tests.responses.csv_data import iris_enrich as iris_enrich_result
from tests.responses.csv_data import iris_investigate as iris_investigate_result


def parse_csv(csv_string):
    return list(csv.DictReader(io.StringIO(csv_string)))


# --- flatten_result ---


def test_flatten_value_with_count_extracted():
    flat = flatten_result(iris_investigate_result())
    assert flat["create_date"] == "2000-01-15"
    assert flat["expiration_date"] == "2030-01-15"
    assert flat["registrar"] == "TEST REGISTRAR, INC."
    assert flat["registrant_name"] == "Test Registrant"
    assert flat["registrant_org"] == "Test Company LLC"


def test_flatten_list_of_value_count_dicts_pipe_joined():
    flat = flatten_result(iris_investigate_result())
    assert flat["email_domain"] == "example-test.com|testregistry.com|testdns.net"
    assert flat["soa_email"] == "hostmaster@testdns.net"
    assert flat["additional_whois_email"] == "abuse@testregistry.com"


def test_flatten_ga4_and_gtm_codes():
    flat = flatten_result(iris_investigate_result())
    assert flat["ga4"] == "G-TESTCODE1"
    assert flat["gtm_codes"] == "GTM-TESTCODE"


def test_flatten_plain_string_list():
    flat = flatten_result(iris_investigate_result())
    assert flat["registrar_status"] == "clienttransferprohibited"


def test_flatten_ip():
    flat = flatten_result(iris_investigate_result())
    assert flat["ip"] == "192.0.2.1"


def test_flatten_name_server():
    flat = flatten_result(iris_investigate_result())
    assert flat["name_server"] == "ns1.testdns.net|ns2.testdns.net"


def test_flatten_mx():
    flat = flatten_result(iris_investigate_result())
    assert flat["mx"] == "mail1.testmail.com|mail2.testmail.com"


def test_flatten_domain_risk_lifts_risk_score():
    flat = flatten_result(iris_investigate_result())
    assert flat["risk_score"] == 25
    assert "domain_risk" not in flat


def test_flatten_empty_list():
    flat = flatten_result(iris_investigate_result())
    assert flat["tags"] == ""


# --- results_to_csv ---


def test_empty_results_returns_empty_string():
    assert results_to_csv([]) == ""


def test_none_value_written_as_empty_string():
    rows = parse_csv(results_to_csv([{"domain": "test.com", "rank": None}]))
    assert rows[0]["rank"] == ""


def test_all_fields_used_when_fields_not_specified():
    flat = flatten_result(iris_investigate_result())
    rows = parse_csv(results_to_csv([iris_investigate_result()]))
    assert set(rows[0].keys()) == set(flat.keys())


def test_selected_fields_only():
    fields = ["domain", "registrar"]
    rows = parse_csv(results_to_csv([iris_investigate_result()], fields=fields))
    assert list(rows[0].keys()) == fields
    assert rows[0]["domain"] == "example-test.com"
    assert rows[0]["registrar"] == "TEST REGISTRAR, INC."


def test_field_order_preserved():
    fields = ["registrar", "domain"]
    rows = parse_csv(results_to_csv([iris_investigate_result()], fields=fields))
    assert list(rows[0].keys()) == ["registrar", "domain"]


def test_extra_fields_ignored():
    rows = parse_csv(results_to_csv([iris_investigate_result()], fields=["domain"]))
    assert list(rows[0].keys()) == ["domain"]


def test_row_count_matches_input():
    rows = parse_csv(results_to_csv([iris_investigate_result(), iris_investigate_result()]))
    assert len(rows) == 2


def test_csv_round_trip():
    fields = [
        "domain",
        "create_date",
        "expiration_date",
        "registrar",
        "ip",
        "name_server",
        "risk_score",
    ]
    rows = parse_csv(results_to_csv([iris_investigate_result()], fields=fields))
    assert len(rows) == 1
    assert rows[0]["domain"] == "example-test.com"
    assert rows[0]["create_date"] == "2000-01-15"
    assert rows[0]["registrar"] == "TEST REGISTRAR, INC."
    assert rows[0]["ip"] == "192.0.2.1"
    assert rows[0]["risk_score"] == "25"


# --- iris_enrich fixture tests (no "count" in value dicts) ---

def test_iris_enrich_value_dict_without_count_extracted():
    flat = flatten_result(iris_enrich_result())
    assert flat["create_date"] == "2005-06-20"
    assert flat["expiration_date"] == "2028-06-20"
    assert flat["registrar"] == "SAMPLE REGISTRAR LLC"
    assert flat["registrant_name"] == "Sample Registrant"


def test_iris_enrich_list_of_value_dicts_without_count_pipe_joined():
    flat = flatten_result(iris_enrich_result())
    assert flat["email_domain"] == "sample-domain.com|sampleregistrar.com"
    assert flat["soa_email"] == "hostmaster@samplens.net"
    assert flat["additional_whois_email"] == "abuse@sampleregistrar.com"


def test_iris_enrich_registrar_status_pipe_joined():
    flat = flatten_result(iris_enrich_result())
    assert flat["registrar_status"] == "clienttransferprohibited|serverdeleteprohibited"


def test_iris_enrich_multiple_ips():
    flat = flatten_result(iris_enrich_result())
    assert flat["ip"] == "203.0.113.5|203.0.113.6"


def test_iris_enrich_name_servers():
    flat = flatten_result(iris_enrich_result())
    assert flat["name_server"] == "ns1.samplens.net|ns2.samplens.net"


def test_iris_enrich_domain_risk():
    flat = flatten_result(iris_enrich_result())
    assert flat["risk_score"] == 10
    assert "domain_risk" not in flat


def test_iris_enrich_csv_round_trip():
    fields = ["domain", "create_date", "registrar", "ip", "risk_score"]
    rows = parse_csv(results_to_csv([iris_enrich_result()], fields=fields))
    assert len(rows) == 1
    assert rows[0]["domain"] == "sample-domain.com"
    assert rows[0]["create_date"] == "2005-06-20"
    assert rows[0]["registrar"] == "SAMPLE REGISTRAR LLC"
    assert rows[0]["ip"] == "203.0.113.5|203.0.113.6"
    assert rows[0]["risk_score"] == "10"
