frappe.provide("frappe.dashboards.chart_sources");
frappe.dashboards.chart_sources["Lucro Bank Balances"] = {
	method: "lucro_branding.lucro_branding.dashboard_chart_source.lucro_bank_balances.lucro_bank_balances.get_data",
	filters: [],
};
