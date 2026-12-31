import frappe
from frappe.utils.dashboard import cache_source

from lucro_branding.number_cards import LPPL, TTV, monthly_weight_sales


@frappe.whitelist()
@cache_source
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
    series = {
        "LPPL": monthly_weight_sales(company=LPPL),
        "Tattva": monthly_weight_sales(company=TTV),
        "Consolidated": monthly_weight_sales(eliminate_interco=True),
    }
    months = sorted({m for s in series.values() for m in s})
    labels = [frappe.utils.formatdate(m + "-01", "MMM YY") for m in months]

    def asp(entry):
        mt, value = entry
        return round(value / mt) if mt else 0

    datasets = [
        {"name": name, "values": [asp(s.get(m, [0, 0])) for m in months]}
        for name, s in series.items()
    ]
    return {"labels": labels, "datasets": datasets, "type": "line"}
