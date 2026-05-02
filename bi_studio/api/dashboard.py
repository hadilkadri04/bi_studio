import frappe
from frappe import _
from frappe.utils import now_datetime

from bi_studio.services.cleanup import delete_dashboard_cascade
from bi_studio.services.export import save_dashboard_png
from bi_studio.services.permissions import ensure_dashboard_access, ensure_dataset_access, ensure_authenticated, is_admin
from bi_studio.services.query import get_chart_data as build_chart_data
from bi_studio.services.query import get_dataset_columns, get_kpi_value
from bi_studio.services.serialization import from_json, to_json
from bi_studio.services.suggestion_engine import dashboard_widget_row


@frappe.whitelist()
def get_dashboards(search=None, dataset=None):
    ensure_authenticated()
    filters = {}
    if dataset:
        filters["dataset"] = dataset
    if not is_admin():
        filters["owner"] = frappe.session.user
    or_filters = {}
    if search:
        or_filters = {"dashboard_name": ["like", f"%{search}%"], "description": ["like", f"%{search}%"]}

    rows = frappe.get_list(
        "BI Dashboard",
        filters=filters,
        or_filters=or_filters,
        fields=[
            "name",
            "dashboard_name",
            "dataset",
            "dashboard_type",
            "is_system_suggested",
            "owner",
            "modified",
            "created_at",
        ],
        order_by="modified desc",
    )
    favorite_names = set(
        frappe.get_all(
            "BI Favorite",
            filters={"user": frappe.session.user, "reference_doctype": "BI Dashboard"},
            pluck="reference_name",
        )
    )
    for row in rows:
        row["dataset_name"] = frappe.db.get_value("BI Dataset", row.dataset, "dataset_name")
        row["widget_count"] = frappe.db.count(
            "BI Dashboard Widget",
            {"parent": row.name, "parenttype": "BI Dashboard"},
        )
        row["is_favorite"] = row.name in favorite_names
    return rows


@frappe.whitelist()
def create_dashboard(dataset_name, dashboard_name=None, description=None, widgets_json=None, filters_json=None, layout_json=None):
    dataset = ensure_dataset_access(dataset_name)
    widgets = from_json(widgets_json, [])
    dashboard = frappe.get_doc(
        {
            "doctype": "BI Dashboard",
            "dashboard_name": dashboard_name or f"Nouveau tableau - {dataset.dataset_name}",
            "description": description,
            "dataset": dataset.name,
            "dashboard_type": "User Created",
            "is_system_suggested": 0,
            "is_user_created": 1,
            "generated_after_import": 0,
            "widgets_json": to_json(widgets),
            "filters_json": filters_json or "{}",
            "layout_json": layout_json or "{}",
            "created_at": now_datetime(),
        }
    )
    sync_widget_rows(dashboard, widgets)
    dashboard.insert(ignore_permissions=True)
    return {"dashboard": dashboard.name, "route": f"/desk/bi_studio/dashboard/{dashboard.name}"}


@frappe.whitelist()
def update_dashboard(dashboard_name, dashboard_title=None, description=None, widgets_json=None, filters_json=None, layout_json=None):
    dashboard = ensure_dashboard_access(dashboard_name, write=True)
    if dashboard_title is not None:
        dashboard.dashboard_name = dashboard_title.strip()
    if description is not None:
        dashboard.description = description
    if widgets_json is not None:
        widgets = from_json(widgets_json, [])
        dashboard.widgets_json = to_json(widgets)
        sync_widget_rows(dashboard, widgets)
    if filters_json is not None:
        dashboard.filters_json = filters_json
    if layout_json is not None:
        dashboard.layout_json = layout_json
    dashboard.save()
    return {"dashboard": dashboard.name}


@frappe.whitelist()
def rename_dashboard(dashboard_name, new_name):
    dashboard = ensure_dashboard_access(dashboard_name, write=True)
    dashboard.dashboard_name = new_name.strip()
    dashboard.save()
    return {"dashboard": dashboard.name, "dashboard_name": dashboard.dashboard_name}


@frappe.whitelist()
def get_dashboard_detail(dashboard_name):
    dashboard = ensure_dashboard_access(dashboard_name)
    dataset = frappe.get_doc("BI Dataset", dashboard.dataset)
    widgets = from_json(dashboard.widgets_json, [])
    rendered_widgets = []

    for widget in widgets:
        if not widget.get("visible", True):
            continue
        rendered = dict(widget)
        if widget.get("widget_type") == "KPI":
            rendered["value"] = get_kpi_value(dataset, widget)
        elif widget.get("widget_type") in {"Chart", "Table"}:
            rendered["data"] = build_chart_data(dataset, widget)
        rendered_widgets.append(rendered)

    latest_analysis = frappe.get_all(
        "BI AI Analysis",
        filters={"dashboard": dashboard.name},
        fields=["name", "analysis_name", "summary_short", "summary_detailed", "generated_at"],
        order_by="generated_at desc",
        limit=1,
    )
    return {
        "dashboard": dashboard.as_dict(),
        "dataset": dataset.as_dict(),
        "columns": get_dataset_columns(dataset.name),
        "widgets": rendered_widgets,
        "latest_analysis": latest_analysis[0] if latest_analysis else None,
        "is_favorite": bool(
            frappe.db.exists(
                "BI Favorite",
                {
                    "user": frappe.session.user,
                    "reference_doctype": "BI Dashboard",
                    "reference_name": dashboard.name,
                },
            )
        ),
    }


@frappe.whitelist()
def delete_dashboard(dashboard_name):
    dashboard = ensure_dashboard_access(dashboard_name, write=True)
    delete_dashboard_cascade(dashboard.name)
    return {"deleted": True}


@frappe.whitelist()
def export_dashboard_png(dashboard_name, image_data=None):
    return save_dashboard_png(dashboard_name, image_data)


@frappe.whitelist()
def generate_suggested_dashboard(dataset_name):
    dataset = ensure_dataset_access(dataset_name, write=True)
    from bi_studio.services.etl import ColumnProfile
    from bi_studio.services.suggestion_engine import generate_definitions, generate_suggested_dashboard as build_dashboard

    profiles = [
        ColumnProfile(
            label=row.column_label,
            name=row.column_name,
            data_type=row.data_type,
            is_numeric=bool(row.is_numeric),
            is_category=bool(row.is_category),
            is_date=bool(row.is_date),
            distinct_count=row.distinct_count,
            null_count=row.null_count,
            sample_values=from_json(row.sample_values_json, []),
        )
        for row in frappe.get_all(
            "BI Dataset Column",
            filters={"parent": dataset.name},
            fields=[
                "column_label",
                "column_name",
                "data_type",
                "is_numeric",
                "is_category",
                "is_date",
                "distinct_count",
                "null_count",
                "sample_values_json",
            ],
        )
    ]
    generate_definitions(dataset, profiles)
    dashboard = build_dashboard(dataset)
    return {"dashboard": dashboard.name}


@frappe.whitelist()
def get_chart_data(dataset_name, widget_json=None):
    dataset = ensure_dataset_access(dataset_name)
    widget = from_json(widget_json, {})
    return build_chart_data(dataset, widget)


@frappe.whitelist()
def save_widget_config(dashboard_name, widgets_json):
    return update_dashboard(dashboard_name, widgets_json=widgets_json)


def sync_widget_rows(dashboard, widgets):
    dashboard.set("widgets", [])
    for widget in widgets:
        dashboard.append("widgets", dashboard_widget_row(widget))
