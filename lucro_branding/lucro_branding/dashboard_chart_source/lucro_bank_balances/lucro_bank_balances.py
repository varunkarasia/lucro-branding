import re

import frappe

from lucro_branding.number_cards import LPPL, bank_rows


def short_label(company, name):
    """'Axis Bank CC 922030062320915' -> 'L · Axis CC ·0915'"""
    n = re.sub(r"\bBank\b", "", name).strip()
    n = re.sub(r"\s{2,}", " ", n)
    digits = re.search(r"(\d{6,})", n)
    if digits:
        n = n.replace(digits.group(1), "·" + digits.group(1)[-4:])
    if len(n) > 18:
        n = n[:17] + "…"
    return ("L · " if company == LPPL else "T · ") + n


@frappe.whitelist()
def get_data(
    chart_name=None,
    chart=None,
    no_cache=None,
    filters=None,
    from_date=None,
    to_date=None,
    timespan=None,
    time_interval=None,
    heatmap_year=None,
):
    rows = bank_rows()
    labels = []
    balances = []
    limits = []
    # sanctioned limits live on Bank Account.sanctioned_limit (custom field,
    # optional) keyed by the GL account name
    limit_map = {}
    if frappe.db.has_column("Bank Account", "sanctioned_limit"):
        for ba in frappe.get_all(
            "Bank Account",
            filters={"is_company_account": 1},
            fields=["account", "sanctioned_limit"],
        ):
            if ba.account and ba.sanctioned_limit:
                acc_name = frappe.db.get_value("Account", ba.account, "account_name")
                limit_map[acc_name] = ba.sanctioned_limit

    for company, name, bal in rows:
        labels.append(short_label(company, name))
        balances.append(round(bal / 1e5, 1))
        limits.append(round(-(limit_map.get(name) or 0) / 1e5, 1))

    datasets = [{"name": "Balance (₹ L)", "values": balances}]
    if any(limits):
        datasets.append({"name": "Limit (₹ L)", "values": limits})
    return {"labels": labels, "datasets": datasets, "type": "bar"}
