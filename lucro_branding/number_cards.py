"""Custom number-card sources for the Lucro Home workspace.

Tonnage and ASP cards over Sales Invoices, this fiscal year.
Only weight UOMs count toward MT and ASP — piece-based lines
(Nos, Sets, OTH) have no mass and are excluded rather than faked.
ASP is ex-GST (base_net_amount of weight lines / their tonnage).
"""

import frappe
from frappe.utils import nowdate

LPPL = "Lucro PlasteCycle Private Limited"
TTV = "Tattva Enterprises LLP"

# stock_uom -> factor to MT
WEIGHT_UOMS = {"Kg": 0.001, "Kgs": 0.001, "Gram": 0.000001, "Tonne": 1.0, "MT": 1.0}


def _fy_bounds():
    from erpnext.accounts.utils import get_fiscal_year

    fy = get_fiscal_year(nowdate(), as_dict=True)
    return fy.year_start_date, fy.year_end_date


def _weight_sales(company=None, eliminate_interco=False):
    """(tonnes, ex-GST value of weight lines) for submitted FY invoices."""
    start, end = _fy_bounds()
    conditions = ""
    values = {"start": start, "end": end}
    if company:
        conditions += " and si.company = %(company)s"
        values["company"] = company
    else:
        # consolidated means LPPL + TTV, never stray/test companies
        conditions += " and si.company in (%(lppl)s, %(ttv)s)"
        values.update(lppl=LPPL, ttv=TTV)
    if eliminate_interco:
        conditions += (
            " and si.customer not in"
            " (select name from `tabCustomer` where is_internal_customer = 1)"
        )
    rows = frappe.db.sql(
        f"""
        select sii.stock_uom, sum(sii.stock_qty), sum(sii.base_net_amount)
        from `tabSales Invoice Item` sii
        join `tabSales Invoice` si on si.name = sii.parent
        where si.docstatus = 1
          and si.posting_date between %(start)s and %(end)s
          {conditions}
        group by sii.stock_uom
        """,
        values,
    )
    mt = sum((qty or 0) * WEIGHT_UOMS.get(uom, 0) for uom, qty, amt in rows)
    value = sum(amt or 0 for uom, qty, amt in rows if uom in WEIGHT_UOMS)
    return mt, value


def monthly_weight_sales(company=None, eliminate_interco=False):
    """Ordered {"YYYY-MM": [tonnes, ex-GST value]} for the current FY."""
    start, end = _fy_bounds()
    conditions = ""
    values = {"start": start, "end": end}
    if company:
        conditions += " and si.company = %(company)s"
        values["company"] = company
    else:
        # consolidated means LPPL + TTV, never stray/test companies
        conditions += " and si.company in (%(lppl)s, %(ttv)s)"
        values.update(lppl=LPPL, ttv=TTV)
    if eliminate_interco:
        conditions += (
            " and si.customer not in"
            " (select name from `tabCustomer` where is_internal_customer = 1)"
        )
    rows = frappe.db.sql(
        f"""
        select date_format(si.posting_date, '%%Y-%%m') as month,
               sii.stock_uom, sum(sii.stock_qty), sum(sii.base_net_amount)
        from `tabSales Invoice Item` sii
        join `tabSales Invoice` si on si.name = sii.parent
        where si.docstatus = 1
          and si.posting_date between %(start)s and %(end)s
          {conditions}
        group by month, sii.stock_uom
        order by month
        """,
        values,
    )
    out = {}
    for month, uom, qty, amt in rows:
        mt, value = out.setdefault(month, [0.0, 0.0])
        factor = WEIGHT_UOMS.get(uom, 0)
        out[month][0] = mt + (qty or 0) * factor
        if uom in WEIGHT_UOMS:
            out[month][1] = value + (amt or 0)
    return out


@frappe.whitelist()
def sales_mt_lppl():
    return round(_weight_sales(company=LPPL)[0], 2)


@frappe.whitelist()
def sales_mt_tattva():
    return round(_weight_sales(company=TTV)[0], 2)


@frappe.whitelist()
def sales_mt_consolidated():
    return round(_weight_sales(eliminate_interco=True)[0], 2)


@frappe.whitelist()
def asp_lppl():
    mt, value = _weight_sales(company=LPPL)
    return round(value / mt) if mt else 0


@frappe.whitelist()
def asp_tattva():
    mt, value = _weight_sales(company=TTV)
    return round(value / mt) if mt else 0


@frappe.whitelist()
def asp_consolidated():
    mt, value = _weight_sales(eliminate_interco=True)
    return round(value / mt) if mt else 0
