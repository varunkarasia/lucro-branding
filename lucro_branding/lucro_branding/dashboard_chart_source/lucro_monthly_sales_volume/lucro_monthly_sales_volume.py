import frappe
from lucro_branding.number_cards import LPPL, TTV, monthly_weight_sales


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
    f = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
    scope = (f or {}).get("scope", "consol")
    kwargs = {
        "lppl": {"company": LPPL},
        "ttv": {"company": TTV},
    }.get(scope, {"eliminate_interco": True})

    data = monthly_weight_sales(**kwargs)
    months = sorted(data)
    labels = [frappe.utils.formatdate(m + "-01", "MMM YY") for m in months]
    return {
        "labels": labels,
        "datasets": [
            {
                "name": "Value (₹ L)",
                "chartType": "bar",
                "values": [round(data[m][1] / 1e5, 1) for m in months],
            },
            {
                "name": "Volume (MT)",
                "chartType": "line",
                "values": [round(data[m][0], 1) for m in months],
            },
        ],
        "type": "axis-mixed",
    }
