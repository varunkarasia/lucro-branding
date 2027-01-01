/* Lucro branding: runtime overrides for values Frappe hardcodes in JS,
   the preprod/staging Zoho-layout skin, and the house login hero. */

(function () {
  // The Zoho-layout skin is scoped to the test benches (preprod + staging);
  // erp.lucro.co.in keeps the plain Lucro theme.
  var zoho = /^(preprod|staging)/.test(window.location.hostname);

  if (zoho && !document.getElementById("zoho-skin")) {
    var l = document.createElement("link");
    l.id = "zoho-skin";
    l.rel = "stylesheet";
    l.href = "/assets/lucro_branding/css/zoho_skin.css?v=6";
    (document.head || document.documentElement).appendChild(l);
  }

  (function apply() {
    if (window.frappe && frappe.utils && frappe.utils.desktop_pallete) {
      // Desk/workspace tiles are painted inline from this palette.
      frappe.utils.desktop_pallete.blue = "#00444e";
      frappe.utils.desktop_pallete.gray = "#5b6b6e";
    } else {
      setTimeout(apply, 50);
    }
  })();

  // The desk sidebar header and app switcher show the installed app's own
  // title ("ERPNext") — present it as Lucro ERP. The title arrives with
  // frappe.boot and re-renders on navigation, so watch the DOM.
  function renameApp(root) {
    (root || document)
      .querySelectorAll(
        ".body-sidebar .header-title, .body-sidebar .header-subtitle, .app-switcher-dropdown .app-title, .navbar .app-title"
      )
      .forEach(function (el) {
        if (el.textContent.trim() === "ERPNext") el.textContent = "Lucro ERP";
      });
    if (window.frappe && frappe.boot) {
      (frappe.boot.app_data || []).forEach(function (a) {
        if (a.app_title === "ERPNext") a.app_title = "Lucro ERP";
      });
      if (
        frappe.boot.apps_data &&
        Array.isArray(frappe.boot.apps_data.apps)
      ) {
        frappe.boot.apps_data.apps.forEach(function (a) {
          if (a.app_title === "ERPNext") a.app_title = "Lucro ERP";
        });
      }
    }
  }
  // Lucro Home gets the dashboard skin (colored KPI tiles, tinted canvas):
  // tag the body whenever the route is on the workspace.
  function dashClass() {
    document.body.classList.toggle(
      "lucro-dash",
      /\/(lucro-home|approvals|accounts-desk|branch-ops|stores)$/.test(
        window.location.pathname
      )
    );
  }
  // The widget DOM carries only random ids, so classify KPI tiles by their
  // visible title for the dashboard CSS to color them.
  function tagTiles() {
    if (!document.body.classList.contains("lucro-dash")) return;
    document
      .querySelectorAll(".widget.number-widget-box:not([data-lucro-tile])")
      .forEach(function (el) {
        var node = el.querySelector(".widget-title");
        var t = node ? node.textContent.trim() : "";
        if (!t) return; // title renders late; retry on next mutation
        var cls = /^Revenue/.test(t)
          ? "revenue"
          : /^EBITDA Margin/.test(t)
            ? "margin"
            : /^EBITDA/.test(t)
              ? "ebitda"
              : /^Volume/.test(t)
                ? "volume"
                : /^ASP/.test(t)
                  ? "asp"
                  : /^Payables/.test(t)
                    ? "payables"
                    : /^Pending Approvals/.test(t)
                      ? "approvals"
                      : /^Bank & Cash/.test(t)
                        ? "bank"
                        : /^OD\/CC/.test(t)
                          ? "od"
                          : /^Open Approvals/.test(t)
                            ? "good"
                            : /^(Waiting|Oldest|Overdue)/.test(t)
                              ? "warn"
                              : /^Cleared Today/.test(t)
                                ? "ok"
                                : "";
        if (cls) el.classList.add("lucro-tile-" + cls);
        el.setAttribute("data-lucro-tile", cls || "plain");
      });
  }
  // Period + branch filter bar for the dashboard. The choice is stored as a
  // user default server-side; cards and charts compute over it, so changing
  // it reloads the page.
  function controlBar() {
    var existing = document.getElementById("lucro-period");
    // the filter bar belongs to Lucro Home only — approval queues are
    // not period-scoped
    if (!/\/lucro-home$/.test(window.location.pathname)) {
      if (existing) existing.remove();
      return;
    }
    if (existing) return;
    var host = document.querySelector(".layout-main-section");
    if (!host || !window.frappe || !frappe.xcall) return;
    var bar = document.createElement("div");
    bar.id = "lucro-period";
    var opts = [
      ["fy", "This FY"],
      ["quarter", "This Quarter"],
      ["month", "This Month"],
      ["last_month", "Last Month"],
    ];
    bar.innerHTML =
      '<span class="lucro-period-label">Period</span>' +
      opts
        .map(function (o) {
          return '<button type="button" data-p="' + o[0] + '">' + o[1] + "</button>";
        })
        .join("") +
      '<span class="lucro-period-label" style="margin-left:18px">Branch</span>' +
      '<select id="lucro-branch"><option value="">All branches</option></select>';
    host.prepend(bar);
    frappe
      .xcall("lucro_branding.number_cards.get_dash_state")
      .then(function (st) {
        bar.querySelectorAll("button").forEach(function (b) {
          b.classList.toggle("active", b.dataset.p === st.period);
        });
        var sel = bar.querySelector("#lucro-branch");
        (st.branches || []).forEach(function (br) {
          var o = document.createElement("option");
          o.value = br;
          o.textContent = br;
          if (br === st.branch) o.selected = true;
          sel.appendChild(o);
        });
      });
    bar.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      frappe
        .xcall("lucro_branding.number_cards.set_dash_period", { period: b.dataset.p })
        .then(function () {
          window.location.reload();
        });
    });
    bar.addEventListener("change", function (e) {
      if (e.target.id !== "lucro-branch") return;
      frappe
        .xcall("lucro_branding.number_cards.set_dash_branch", { branch: e.target.value })
        .then(function () {
          window.location.reload();
        });
    });
  }

  // One front door (preprod trial): a bare /desk always lands on Lucro
  // Home; pure approvers land on the Approvals desk. Stops the desk from
  // reopening whatever app someone wandered into last.
  function landing() {
    if (!/preprod/.test(location.host)) return;
    var p = location.pathname;
    if (p !== "/desk" && p !== "/desk/") return;
    var roles = (window.frappe && frappe.user_roles) || [];
    var isAdmin = roles.indexOf("System Manager") !== -1;
    var approver =
      !isAdmin &&
      roles.some(function (r) {
        return r.indexOf("Approver") !== -1;
      });
    window.location.replace(
      approver ? "/desk/lucro/approvals" : "/desk/lucro/lucro-home"
    );
  }

  // The v16 dock (leftmost icon rail) has no labels and clips overflow,
  // so icons are unidentifiable. Fixed-position tooltip beside the rail.
  function dockTips() {
    if (window.__lucroDockTip) return;
    window.__lucroDockTip = true;
    var tip = document.createElement("div");
    tip.className = "lucro-dock-tip";
    document.body.appendChild(tip);
    document.addEventListener("mouseover", function (e) {
      var it =
        e.target.closest &&
        e.target.closest(".dock .dock-item, .dock .shell-header");
      var label =
        it && (it.getAttribute("aria-label") || it.getAttribute("title"));
      if (!label) {
        tip.style.display = "none";
        return;
      }
      var r = it.getBoundingClientRect();
      tip.textContent = label;
      tip.style.display = "block";
      tip.style.top = r.top + r.height / 2 + "px";
      tip.style.left = r.right + 10 + "px";
    });
  }

  function watchAppTitle() {
    renameApp();
    dashClass();
    tagTiles();
    controlBar();
    dockTips();
    landing();
    new MutationObserver(function () {
      renameApp();
      dashClass();
      tagTiles();
      controlBar();
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", watchAppTitle);
  } else {
    watchAppTitle();
  }

  // Split login, same as the other Lucro apps: teal hero on the left,
  // the sign-in card on the white right half. CSS lives in lucro.css.
  function loginHero() {
    if (!document.body || !document.querySelector(".for-login")) return;
    if (document.querySelector(".lucro-hero")) return;
    document.body.classList.add("lucro-auth-split");
    var h = document.createElement("section");
    h.className = "lucro-hero";
    h.innerHTML =
      '<img src="/assets/lucro_branding/images/lucro-logo-white.png" alt="Lucro">' +
      '<div class="suite-tag">Lucro ERP</div>' +
      "<h1>The whole business, one ledger.</h1>" +
      "<p>Accounts, stock, production and GST compliance for Lucro PlasteCycle " +
      "and Tattva Enterprises — in one place.</p>" +
      "<ol>" +
      "<li>Invoices and payments, branch-wise across 11 GSTINs</li>" +
      "<li>Stock and production, from sorting to recycled granules</li>" +
      "<li>Maker–checker approval on every voucher</li>" +
      "<li>GST returns and e-invoicing built in</li>" +
      "</ol>";
    document.body.appendChild(h);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", loginHero);
  } else {
    loginHero();
  }
})();
