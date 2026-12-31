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


PERIODS = ("fy", "quarter", "month", "last_month")


def _period_bounds():
    """Bounds of the dashboard period the user picked (default: this FY)."""
    from frappe.utils import add_months, get_first_day, get_last_day, get_quarter_start

    p = frappe.defaults.get_user_default("lucro_dash_period") or "fy"
    today = nowdate()
    if p == "quarter":
        return get_quarter_start(today), today
    if p == "month":
        return get_first_day(today), today
    if p == "last_month":
        last = add_months(today, -1)
        return get_first_day(last), get_last_day(last)
    return _fy_bounds()


@frappe.whitelist()
def get_dash_period():
    return frappe.defaults.get_user_default("lucro_dash_period") or "fy"


@frappe.whitelist()
def set_dash_period(period):
    if period not in PERIODS:
        frappe.throw("Unknown period")
    frappe.defaults.set_user_default("lucro_dash_period", period)
    _drop_card_cache()
    return period


@frappe.whitelist()
def set_dash_branch(branch=None):
    if branch and not frappe.db.exists("Branch", branch):
        frappe.throw("Unknown branch")
    frappe.defaults.set_user_default("lucro_dash_branch", branch or "")
    _drop_card_cache()
    return branch


@frappe.whitelist()
def get_dash_state():
    """Current period + branch and the branch list, for the dashboard bar."""
    branches = []
    if frappe.db.exists("DocType", "Branch"):
        branches = frappe.get_all("Branch", pluck="name", order_by="name")
    return {
        "period": get_dash_period(),
        "branch": frappe.defaults.get_user_default("lucro_dash_branch") or "",
        "branches": branches,
    }


def _drop_card_cache():
    try:  # drop cached card/chart results so the reload recomputes
        frappe.cache.delete_keys("number_card")
        frappe.cache.delete_keys("chart-data")
    except Exception:
        pass


def _branch_filter(table_alias, doctype, conditions, values):
    """Append the user's branch filter when the doctype carries a branch field."""
    branch = frappe.defaults.get_user_default("lucro_dash_branch")
    if branch and frappe.db.has_column(doctype, "branch"):
        conditions += f" and {table_alias}.branch = %(branch)s"
        values["branch"] = branch
    return conditions


def _weight_sales(company=None, eliminate_interco=False):
    """(tonnes, ex-GST value of weight lines), dashboard period + branch."""
    start, end = _period_bounds()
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
    conditions = _branch_filter("si", "Sales Invoice", conditions, values)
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
    conditions = _branch_filter("si", "Sales Invoice", conditions, values)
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


def _ebitda(company=None):
    """EBITDA in INR from the GL over the dashboard period: net profit of
    Income/Expense accounts plus add-backs (depreciation, amortisation,
    interest/finance costs, income tax). GST is a balance-sheet item."""
    start, end = _period_bounds()
    companies = [company] if company else [LPPL, TTV]
    values = {"companies": companies, "start": start, "end": end}
    conditions = _branch_filter("gle", "GL Entry", "", values)
    rows = frappe.db.sql(
        f"""
        select a.root_type, lower(a.account_name), a.account_type,
               sum(gle.credit - gle.debit)
        from `tabGL Entry` gle
        join `tabAccount` a on a.name = gle.account
        where gle.company in %(companies)s
          and gle.is_cancelled = 0
          and gle.posting_date between %(start)s and %(end)s
          and a.root_type in ('Income', 'Expense')
          {conditions}
        group by a.name
        """,
        values,
    )
    ADDBACK = ("depreciat", "amortis", "amortiz", "interest", "finance cost",
               "income tax")
    profit = 0.0
    addbacks = 0.0
    income = 0.0
    for root_type, name, account_type, credit_minus_debit in rows:
        amt = credit_minus_debit or 0
        profit += amt  # income is credit-positive, expenses net negative
        if root_type == "Income":
            income += amt
        is_addback = account_type == "Depreciation" or any(k in (name or "") for k in ADDBACK)
        if root_type == "Expense" and is_addback:
            addbacks += -amt  # expense balances are debit-positive
    return profit + addbacks, income


@frappe.whitelist()
def ebitda_cr_lppl():
    return round(_ebitda(LPPL)[0] / 1e7, 2)


@frappe.whitelist()
def ebitda_cr_tattva():
    return round(_ebitda(TTV)[0] / 1e7, 2)


@frappe.whitelist()
def ebitda_cr_consolidated():
    return round(_ebitda()[0] / 1e7, 2)


def _ebitda_pct(company=None):
    ebitda, income = _ebitda(company)
    return round(ebitda / income * 100, 1) if income else 0


@frappe.whitelist()
def ebitda_pct_lppl():
    return _ebitda_pct(LPPL)


@frappe.whitelist()
def ebitda_pct_tattva():
    return _ebitda_pct(TTV)


@frappe.whitelist()
def ebitda_pct_consolidated():
    return _ebitda_pct()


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
    """₹/Kg, ex-GST."""
    mt, value = _weight_sales(company=LPPL)
    return round(value / (mt * 1000), 2) if mt else 0


@frappe.whitelist()
def asp_tattva():
    """₹/Kg, ex-GST."""
    mt, value = _weight_sales(company=TTV)
    return round(value / (mt * 1000), 2) if mt else 0


@frappe.whitelist()
def asp_consolidated():
    """₹/Kg, ex-GST."""
    mt, value = _weight_sales(eliminate_interco=True)
    return round(value / (mt * 1000), 2) if mt else 0


def _revenue(company=None, eliminate_interco=False):
    """Invoice value (incl. taxes) over the dashboard period + branch."""
    start, end = _period_bounds()
    conditions = ""
    values = {"start": start, "end": end}
    if company:
        conditions += " and si.company = %(company)s"
        values["company"] = company
    else:
        conditions += " and si.company in (%(lppl)s, %(ttv)s)"
        values.update(lppl=LPPL, ttv=TTV)
    if eliminate_interco:
        conditions += (
            " and si.customer not in"
            " (select name from `tabCustomer` where is_internal_customer = 1)"
        )
    conditions = _branch_filter("si", "Sales Invoice", conditions, values)
    total = frappe.db.sql(
        f"""
        select sum(si.base_grand_total)
        from `tabSales Invoice` si
        where si.docstatus = 1
          and si.posting_date between %(start)s and %(end)s
          {conditions}
        """,
        values,
    )
    return (total and total[0][0]) or 0


@frappe.whitelist()
def revenue_cr_lppl():
    return round(_revenue(LPPL) / 1e7, 2)


@frappe.whitelist()
def revenue_cr_tattva():
    return round(_revenue(TTV) / 1e7, 2)


@frappe.whitelist()
def revenue_cr_consolidated():
    return round(_revenue(eliminate_interco=True) / 1e7, 2)


# expense heads that are COGS-flavoured stay out of the top-expenses chart
COGS_TYPES = ("Cost of Goods Sold", "Stock Adjustment", "Expenses Included In Valuation")
COGS_NAMES = ("cost of goods", "purchas", "raw material", "material consum",
              "opening stock", "closing stock", "stock adj")


# ---------- approver dashboard ----------

def _wf_conditions(values):
    """Scope Workflow Actions to the session user where the schema allows."""
    cond = ""
    if frappe.db.has_column("Workflow Action", "user") and frappe.session.user != "Administrator":
        cond = " and user = %(user)s"
        values["user"] = frappe.session.user
    return cond


@frappe.whitelist()
def approvals_open():
    values = {}
    cond = _wf_conditions(values)
    return frappe.db.sql(
        f"select count(*) from `tabWorkflow Action` where status = 'Open' {cond}", values
    )[0][0]


@frappe.whitelist()
def approvals_open_3d():
    from frappe.utils import add_days

    values = {"cutoff": add_days(nowdate(), -3)}
    cond = _wf_conditions(values)
    return frappe.db.sql(
        f"""select count(*) from `tabWorkflow Action`
            where status = 'Open' and date(creation) <= %(cutoff)s {cond}""",
        values,
    )[0][0]


@frappe.whitelist()
def approvals_done_today():
    values = {"today": nowdate()}
    cond = _wf_conditions(values)
    return frappe.db.sql(
        f"""select count(*) from `tabWorkflow Action`
            where status != 'Open' and date(modified) = %(today)s {cond}""",
        values,
    )[0][0]


@frappe.whitelist()
def approvals_oldest_days():
    values = {}
    cond = _wf_conditions(values)
    oldest = frappe.db.sql(
        f"select min(creation) from `tabWorkflow Action` where status = 'Open' {cond}", values
    )[0][0]
    if not oldest:
        return 0
    from frappe.utils import date_diff

    return date_diff(nowdate(), oldest)


def bank_rows():
    """[(company, account_name, balance INR)] for Bank/Cash GL accounts,
    as of today (point-in-time, not period-filtered)."""
    return frappe.db.sql(
        """
        select a.company, a.account_name, sum(gle.debit - gle.credit) as bal
        from `tabGL Entry` gle
        join `tabAccount` a on a.name = gle.account
        where gle.company in (%(lppl)s, %(ttv)s)
          and gle.is_cancelled = 0
          and a.account_type in ('Bank', 'Cash')
          and lower(a.account_name) not like '%%clearing%%'
        group by a.name
        having abs(bal) > 0.005
        order by bal
        """,
        {"lppl": LPPL, "ttv": TTV},
    )


@frappe.whitelist()
def bank_cash_cr_lppl():
    return round(sum(b for c, n, b in bank_rows() if c == LPPL and b > 0) / 1e7, 2)


@frappe.whitelist()
def bank_cash_cr_tattva():
    return round(sum(b for c, n, b in bank_rows() if c == TTV and b > 0) / 1e7, 2)


@frappe.whitelist()
def od_drawn_cr_total():
    """OD/CC drawn = negative bank balances, shown positive."""
    return round(-sum(b for c, n, b in bank_rows() if b < 0) / 1e7, 2)


def top_expense_heads(limit=8):
    """[(account_name, amount INR)] over the dashboard period + branch,
    both companies, excluding COGS-type heads."""
    start, end = _period_bounds()
    values = {"start": start, "end": end, "lppl": LPPL, "ttv": TTV, "limit": int(limit)}
    conditions = _branch_filter("gle", "GL Entry", "", values)
    rows = frappe.db.sql(
        f"""
        select a.account_name, a.account_type, sum(gle.debit - gle.credit) as amt
        from `tabGL Entry` gle
        join `tabAccount` a on a.name = gle.account
        where gle.company in (%(lppl)s, %(ttv)s)
          and gle.is_cancelled = 0
          and gle.posting_date between %(start)s and %(end)s
          and a.root_type = 'Expense'
          {conditions}
        group by a.account_name, a.account_type
        having amt > 0
        order by amt desc
        """,
        values,
    )
    out = []
    for name, account_type, amt in rows:
        lname = (name or "").lower()
        if account_type in COGS_TYPES or any(k in lname for k in COGS_NAMES):
            continue
        out.append((name, amt))
        if len(out) >= int(limit):
            break
    return out
