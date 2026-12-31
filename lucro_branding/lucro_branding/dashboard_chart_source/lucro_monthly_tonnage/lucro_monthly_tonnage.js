frappe.provide("frappe.dashboards.chart_sources");
frappe.dashboards.chart_sources["Lucro Monthly Tonnage"] = {
	method: "lucro_branding.lucro_branding.dashboard_chart_source.lucro_monthly_tonnage.lucro_monthly_tonnage.get_data",
	filters: [],
};
