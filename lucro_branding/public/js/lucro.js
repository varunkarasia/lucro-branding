/* Lucro branding: runtime overrides for values Frappe hardcodes in JS,
   plus the preprod-only Zoho-Books skin. */

(function () {
  // The Zoho-style skin is an experiment scoped to preprod hosts only;
  // erp.lucro.in and staging keep the plain Lucro theme.
  var zoho = /^preprod/.test(window.location.hostname);

  if (zoho && !document.getElementById("zoho-skin")) {
    var l = document.createElement("link");
    l.id = "zoho-skin";
    l.rel = "stylesheet";
    l.href = "/assets/lucro_branding/css/zoho_skin.css?v=2";
    (document.head || document.documentElement).appendChild(l);
  }

  (function apply() {
    if (window.frappe && frappe.utils && frappe.utils.desktop_pallete) {
      // Desk/workspace tiles are painted inline from this palette.
      frappe.utils.desktop_pallete.blue = zoho ? "#408dfb" : "#00444e";
      frappe.utils.desktop_pallete.gray = zoho ? "#5b6b7a" : "#5b6b6e";
    } else {
      setTimeout(apply, 50);
    }
  })();
})();
