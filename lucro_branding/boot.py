"""Boot-time branding and navigation shaping.

Everything the desk reads from frappe.boot.app_data flows through here:
the sidebar header, the app switcher and the /apps screen.
"""

import frappe

APP_TITLES = {"erpnext": "Lucro ERP", "lucro_branding": "Lucro"}


def extend_bootinfo(bootinfo):
	for app in bootinfo.get("app_data") or []:
		title = APP_TITLES.get(app.get("app_name"))
		if title:
			app["app_title"] = title
		# the Lucro app leads the switcher and the apps screen
		if app.get("app_name") == "lucro_branding":
			app["sequence_id"] = -1

	# preprod trial: regular users do not see the Framework app at all
	if frappe.local.site.startswith("preprod") and "System Manager" not in frappe.get_roles():
		for app in bootinfo.get("app_data") or []:
			if app.get("app_name") == "frappe":
				app["on_apps_screen"] = 0
