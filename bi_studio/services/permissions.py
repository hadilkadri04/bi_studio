import frappe
from frappe import _


USER_ROLE = "User du wizio"


def is_admin(user=None):
    user = user or frappe.session.user
    if user == "Administrator":
        return True
    return "System Manager" in frappe.get_roles(user)


def ensure_authenticated():
    if frappe.session.user == "Guest":
        frappe.throw(_("Veuillez vous connecter pour utiliser BI Studio."), frappe.PermissionError)


def ensure_admin():
    ensure_authenticated()
    if not is_admin():
        frappe.throw(_("Accès administrateur requis."), frappe.PermissionError)


def _owner_condition(doctype, user):
    if is_admin(user):
        return ""
    return f"`tab{doctype}`.`owner` = {frappe.db.escape(user)}"


def get_dataset_permission_query(user):
    return _owner_condition("BI Dataset", user)


def get_dashboard_permission_query(user):
    return _owner_condition("BI Dashboard", user)


def get_ai_analysis_permission_query(user):
    return _owner_condition("BI AI Analysis", user)


def get_favorite_permission_query(user):
    if is_admin(user):
        return ""
    return f"`tabBI Favorite`.`user` = {frappe.db.escape(user)}"


def get_import_job_permission_query(user):
    if is_admin(user):
        return ""
    return f"`tabBI Import Job`.`imported_by` = {frappe.db.escape(user)}"


def has_dataset_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if is_admin(user):
        return True
    if ptype in {"read", "select", None, "write", "delete"}:
        return doc.owner == user
    return False


def has_dashboard_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if is_admin(user):
        return True
    if doc.owner == user:
        return True
    if getattr(doc, "dataset", None):
        owner = frappe.db.get_value("BI Dataset", doc.dataset, "owner")
        return owner == user and ptype in {"read", "select", None}
    return False


def has_ai_analysis_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if is_admin(user):
        return True
    if doc.owner == user:
        return True
    if getattr(doc, "dashboard", None):
        owner = frappe.db.get_value("BI Dashboard", doc.dashboard, "owner")
        return owner == user and ptype in {"read", "select", None}
    return False


def has_favorite_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    return is_admin(user) or doc.user == user


def has_import_job_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    return is_admin(user) or doc.imported_by == user or doc.owner == user


def ensure_dataset_access(dataset_name, write=False):
    ensure_authenticated()
    dataset = frappe.get_doc("BI Dataset", dataset_name)
    if not has_dataset_permission(dataset, "write" if write else "read"):
        frappe.throw(_("Vous n'avez pas accès à ce dataset."), frappe.PermissionError)
    return dataset


def ensure_dashboard_access(dashboard_name, write=False):
    ensure_authenticated()
    dashboard = frappe.get_doc("BI Dashboard", dashboard_name)
    if not has_dashboard_permission(dashboard, "write" if write else "read"):
        frappe.throw(_("Vous n'avez pas accès à ce tableau de bord."), frappe.PermissionError)
    return dashboard


def ensure_ai_analysis_access(analysis_name, write=False):
    ensure_authenticated()
    analysis = frappe.get_doc("BI AI Analysis", analysis_name)
    if not has_ai_analysis_permission(analysis, "write" if write else "read"):
        frappe.throw(_("Vous n'avez pas accès à cette analyse IA."), frappe.PermissionError)
    return analysis

