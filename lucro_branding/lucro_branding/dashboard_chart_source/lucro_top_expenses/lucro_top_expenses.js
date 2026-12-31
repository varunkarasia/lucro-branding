frappe.provide("frappe.dashboards.chart_sources");
frappe.dashboards.chart_sources["Lucro Top Expenses"] = {
	method: "lucro_branding.lucro_branding.dashboard_chart_source.lucro_top_expenses.lucro_top_expenses.get_data",
	filters: [],
};
