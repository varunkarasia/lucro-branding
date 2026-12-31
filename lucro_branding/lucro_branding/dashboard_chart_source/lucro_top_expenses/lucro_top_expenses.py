import frappe

from lucro_branding.number_cards import top_expense_heads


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
    rows = top_expense_heads(limit=8)
    labels = [(name if len(name) <= 22 else name[:21] + "…") for name, _ in rows]
    return {
        "labels": labels,
        "datasets": [
            {"name": "₹ L", "values": [round(amt / 1e5, 1) for _, amt in rows]}
        ],
        "type": "bar",
    }
