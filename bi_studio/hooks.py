from . import __version__ as app_version

app_name = "bi_studio"
app_title = "BI Studio"
app_publisher = "Wizio ERP"
app_description = "Modern BI Studio for ERPNext"
app_email = "support@example.com"
app_license = "MIT"
app_version = app_version
app_logo_url = "/assets/frappe/images/wizio-logo.png"
app_home = "/desk/bi_studio"

after_install = "bi_studio.install.after_install"
after_migrate = "bi_studio.install.after_migrate"

app_include_css = []
app_include_js = []

website_route_rules = [
    {"from_route": "/bi-studio", "to_route": "bi-studio"},
]

permission_query_conditions = {
    "BI Dataset": "bi_studio.services.permissions.get_dataset_permission_query",
    "BI Dashboard": "bi_studio.services.permissions.get_dashboard_permission_query",
    "BI AI Analysis": "bi_studio.services.permissions.get_ai_analysis_permission_query",
    "BI Favorite": "bi_studio.services.permissions.get_favorite_permission_query",
    "BI Import Job": "bi_studio.services.permissions.get_import_job_permission_query",
}

has_permission = {
    "BI Dataset": "bi_studio.services.permissions.has_dataset_permission",
    "BI Dashboard": "bi_studio.services.permissions.has_dashboard_permission",
    "BI AI Analysis": "bi_studio.services.permissions.has_ai_analysis_permission",
    "BI Favorite": "bi_studio.services.permissions.has_favorite_permission",
    "BI Import Job": "bi_studio.services.permissions.has_import_job_permission",
}
