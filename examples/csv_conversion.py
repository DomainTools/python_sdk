import csv
import io

from domaintools import API


def flatten_result(result):
    """
    Flatten a single iris_enrich/iris_investigate result dict into a flat dict
    suitable for CSV output.

    Handles the common iris field shapes:
      - {"value": x}              → x
      - [{"value": x}, ...]       → pipe-joined string of values
      - plain scalars/lists       → kept as-is
      - ip/mx/name_server lists   → pipe-joined primary host or address values
      - domain_risk               → lifts risk_score to top-level column
    """
    flat = {}
    for key, val in result.items():
        if isinstance(val, dict) and "value" in val:
            flat[key] = val["value"]
        elif (
            isinstance(val, list) and val and all(isinstance(v, dict) and "value" in v for v in val)
        ):
            flat[key] = "|".join(str(v["value"]) for v in val)
        elif isinstance(val, list) and all(isinstance(v, str) for v in val):
            flat[key] = "|".join(val)
        elif key == "domain_risk":
            flat["risk_score"] = val.get("risk_score", "")
        elif key == "ip":
            flat["ip"] = "|".join(ip.get("address", {}).get("value", "") for ip in val)
        elif key == "name_server":
            flat["name_server"] = "|".join(ns.get("host", {}).get("value", "") for ns in val)
        elif key == "mx":
            flat["mx"] = "|".join(mx.get("host", {}).get("value", "") for mx in val)
        elif isinstance(val, (str, int, float, bool)) or val is None:
            flat[key] = val
        else:
            flat[key] = str(val)
    return flat


def results_to_csv(results, fields=None):
    """
    Convert a list of iris_enrich/iris_investigate result dicts to a CSV string.
    Pass `fields` to select and order specific columns; omit to use all keys
    from the first result.
    """
    if not results:
        return ""

    flat_results = [flatten_result(r) for r in results]

    if fields is None:
        fields = list(flat_results[0].keys())

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(flat_results)
    return output.getvalue()


def sample_iris_investigate_to_csv(dt_api):
    """
    Fetch iris_investigate results for a set of domains and write them to a CSV file.
    """
    domains = "google.com, example.com"
    response = dt_api.iris_investigate(domains=domains)
    results = response.get("results") or []

    fields = [
        "domain",
        "create_date",
        "expiration_date",
        "registrar",
        "popularity_rank",
        "risk_score",
    ]
    csv_output = results_to_csv(results, fields=fields)

    with open("iris_investigate_results.csv", "w", newline="") as f:
        f.write(csv_output)

    print(csv_output)


def sample_iris_enrich_to_csv(dt_api):
    """
    Fetch iris_enrich results and write them to a CSV file.
    """
    response = dt_api.iris_enrich("google.com")
    results = response.get("results") or []

    csv_output = results_to_csv(results)

    with open("iris_enrich_results.csv", "w", newline="") as f:
        f.write(csv_output)

    print(csv_output)


if __name__ == "__main__":
    dt_api = API(USER_NAME, KEY)
    sample_iris_investigate_to_csv(dt_api)
    sample_iris_enrich_to_csv(dt_api)
