frappe.provide("frappe.dashboards.chart_sources");
frappe.dashboards.chart_sources["Lucro Monthly Sales Volume"] = {
	method: "lucro_branding.lucro_branding.dashboard_chart_source.lucro_monthly_sales_volume.lucro_monthly_sales_volume.get_data",
	filters: [
		{
			fieldname: "scope",
			label: __("Scope"),
			fieldtype: "Select",
			options: ["consol", "lppl", "ttv"],
			default: "consol",
		},
	],
};
