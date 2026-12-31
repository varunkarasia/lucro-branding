import frappe

from lucro_branding.number_cards import LPPL, bank_rows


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
        prefix = "L · " if company == LPPL else "T · "
        label = prefix + (name if len(name) <= 20 else name[:19] + "…")
        labels.append(label)
        balances.append(round(bal / 1e5, 1))
        limits.append(round(-(limit_map.get(name) or 0) / 1e5, 1))

    datasets = [{"name": "Balance (₹ L)", "values": balances}]
    if any(limits):
        datasets.append({"name": "Limit (₹ L)", "values": limits})
    return {"labels": labels, "datasets": datasets, "type": "bar"}
