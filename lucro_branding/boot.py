"""Boot-time branding: house names for the apps everywhere the desk reads
frappe.boot.app_data (sidebar header, app switcher, /apps screen). The
lucro_branding app carries no desk UI of its own, so it is dropped from
the app switcher."""

APP_TITLES = {"erpnext": "Lucro ERP"}


def extend_bootinfo(bootinfo):
	apps = [a for a in (bootinfo.get("app_data") or [])
			if a.get("app_name") != "lucro_branding"]
	for app in apps:
		title = APP_TITLES.get(app.get("app_name"))
		if title:
			app["app_title"] = title
	bootinfo["app_data"] = apps
