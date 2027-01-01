"""Boot-time branding: house names for the apps everywhere the desk reads
frappe.boot.app_data (sidebar header, app switcher, /apps screen)."""

APP_TITLES = {"erpnext": "Lucro ERP", "lucro_branding": "Lucro"}


def extend_bootinfo(bootinfo):
	for app in bootinfo.get("app_data") or []:
		title = APP_TITLES.get(app.get("app_name"))
		if title:
			app["app_title"] = title
