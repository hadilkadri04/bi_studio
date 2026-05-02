import frappe


SIDEBAR_VISIBLE_MODULE = "Desk"
ADMIN_DISPLAY_CONDITION = "frappe.session.user === 'Administrator' || frappe.user.has_role('System Manager')"


def after_install():
    ensure_wizio_role()
    ensure_workspace_sidebar()
    ensure_desktop_icon()


def after_migrate():
    ensure_workspace_sidebar()
    ensure_desktop_icon()


def ensure_wizio_role():
    if not frappe.db.exists("Role", "User du wizio"):
        role = frappe.get_doc({"doctype": "Role", "role_name": "User du wizio", "desk_access": 1})
        role.insert(ignore_permissions=True)


def ensure_workspace_sidebar():
    if frappe.db.exists("Workspace Sidebar", "BI Studio"):
        sidebar = frappe.get_doc("Workspace Sidebar", "BI Studio")
        sidebar.title = "BI Studio"
        sidebar.header_icon = "bar-chart-3"
        # Frappe filters workspace sidebars with `permitted_modules`.
        # `Desk` keeps this app-level navigation visible to every Desk user while
        # BI Studio APIs still enforce document ownership and admin permissions.
        sidebar.module = SIDEBAR_VISIBLE_MODULE
        sidebar.app = "bi_studio"
        sidebar.standard = 1
        sidebar.set("items", [])
    else:
        sidebar = frappe.get_doc(
            {
                "doctype": "Workspace Sidebar",
                "name": "BI Studio",
                "title": "BI Studio",
                "header_icon": "bar-chart-3",
                "module": SIDEBAR_VISIBLE_MODULE,
                "app": "bi_studio",
                "standard": 1,
            }
        )

    for item in get_sidebar_items():
        sidebar.append("items", item)

    if sidebar.is_new():
        sidebar.insert(ignore_permissions=True)
    else:
        sidebar.save(ignore_permissions=True)


def ensure_desktop_icon():
    if frappe.db.exists("Desktop Icon", "BI Studio"):
        icon = frappe.get_doc("Desktop Icon", "BI Studio")
        icon.icon_type = "Link"
        icon.link_type = "Workspace Sidebar"
        icon.link_to = "BI Studio"
        icon.sidebar = "BI Studio"
        icon.link = None
        icon.icon = "bar-chart-3"
        icon.app = "bi_studio"
        icon.standard = 1
        icon.hidden = 0
        icon.idx = 120
        icon.save(ignore_permissions=True)
    else:
        icon = frappe.get_doc(
            {
                "doctype": "Desktop Icon",
                "label": "BI Studio",
                "icon_type": "Link",
                "link_type": "Workspace Sidebar",
                "link_to": "BI Studio",
                "sidebar": "BI Studio",
                "icon": "bar-chart-3",
                "app": "bi_studio",
                "standard": 1,
                "hidden": 0,
                "idx": 120,
                "roles": [],
            }
        )
        icon.insert(ignore_permissions=True)

    clear_desktop_cache()


def get_sidebar_items():
    admin_depends_on = ADMIN_DISPLAY_CONDITION
    return [
        sidebar_link("BI Studio", "/desk/bi_studio", "bar-chart-3"),
        sidebar_section("Mes données"),
        sidebar_link("Datasets", "/desk/bi_studio/datasets", "database"),
        sidebar_link("Tableaux de bord", "/desk/bi_studio/dashboards", "layout-dashboard"),
        sidebar_link("AI Analyses", "/desk/bi_studio/ai-analyses", "sparkles"),
        sidebar_link("Favorites", "/desk/bi_studio/favorites", "star"),
        sidebar_section("Administration", admin_depends_on),
        sidebar_link("Admin Dashboard", "/desk/bi_studio/admin", "activity", admin_depends_on),
        sidebar_link("All Datasets", "/desk/bi_studio/admin/datasets", "database", admin_depends_on),
        sidebar_link("All Dashboards", "/desk/bi_studio/admin/dashboards", "layout-dashboard", admin_depends_on),
        sidebar_link("All AI Analyses", "/desk/bi_studio/admin/ai-analyses", "sparkles", admin_depends_on),
        sidebar_link("Import Jobs", "/desk/bi_studio/admin/import-jobs", "upload-cloud", admin_depends_on),
    ]


def sidebar_section(label, display_depends_on=None):
    return {
        "label": label,
        "type": "Section Break",
        "child": 0,
        "collapsible": 1,
        "indent": 0,
        "keep_closed": 0,
        "show_arrow": 0,
        "display_depends_on": display_depends_on,
    }


def sidebar_link(label, url, icon, display_depends_on=None):
    return {
        "label": label,
        "type": "Link",
        "link_type": "URL",
        "url": url,
        "icon": icon,
        "child": 0,
        "collapsible": 0,
        "indent": 0,
        "keep_closed": 0,
        "show_arrow": 0,
        "display_depends_on": display_depends_on,
    }


def clear_desktop_cache():
    try:
        from frappe.desk.doctype.desktop_icon.desktop_icon import clear_desktop_icons_cache

        clear_desktop_icons_cache("Administrator")
        clear_desktop_icons_cache(frappe.session.user)
    except Exception:
        frappe.clear_cache()
