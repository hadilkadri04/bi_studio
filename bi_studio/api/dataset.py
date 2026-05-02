import frappe
from frappe import _
from frappe.utils import now_datetime

from bi_studio.services.etl import (
    build_dataset_columns,
    clean_dataframe,
    create_import_job,
    preview_excel,
    read_excel_file,
    resolve_file,
)
from bi_studio.services.cleanup import delete_dataset_cascade
from bi_studio.services.export import export_clean_dataset_file
from bi_studio.services.permissions import ensure_authenticated, ensure_dataset_access, is_admin
from bi_studio.services.query import get_chart_data as build_chart_data
from bi_studio.services.query import get_clean_rows, get_dataset_columns, get_kpi_value
from bi_studio.services.serialization import from_json, to_json
from bi_studio.services.suggestion_engine import generate_definitions, generate_suggested_dashboard
from bi_studio.services.warehouse import create_analytical_tables


@frappe.whitelist()
def preview_dataset(file_url=None, file_name=None):
    ensure_authenticated()
    return preview_excel(file_url=file_url, file_name=file_name)


@frappe.whitelist()
def import_dataset(file_url=None, file_name=None, dataset_name=None, description=None, tags=None):
    ensure_authenticated()
    file_doc, path = resolve_file(file_url=file_url, file_name=file_name)
    job = create_import_job(file_doc)
    dataset = None

    try:
        raw_df = read_excel_file(path)
        clean_df, profiles = clean_dataframe(raw_df)
        dataset_title = unique_dataset_name(dataset_name or file_doc.file_name.rsplit(".", 1)[0])

        dataset = frappe.get_doc(
            {
                "doctype": "BI Dataset",
                "dataset_name": dataset_title,
                "description": description,
                "tags": tags,
                "status": "Processing",
                "source_file": file_doc.file_url,
                "row_count": len(clean_df.index),
                "column_count": len(clean_df.columns),
                "imported_at": now_datetime(),
                "import_job": job.name,
            }
        )
        build_dataset_columns(dataset, profiles)
        dataset.insert(ignore_permissions=True)

        create_analytical_tables(dataset, raw_df, clean_df, profiles)
        dataset.status = "Ready"
        dataset.save(ignore_permissions=True)

        generate_definitions(dataset, profiles)
        dashboard = generate_suggested_dashboard(dataset, job)

        job.dataset = dataset.name
        job.status = "Success"
        job.finished_at = now_datetime()
        job.row_count = dataset.row_count
        job.column_count = dataset.column_count
        job.save(ignore_permissions=True)

        return {
            "dataset": dataset.name,
            "dataset_name": dataset.dataset_name,
            "suggested_dashboard": dashboard.name,
            "route": f"/desk/bi_studio/dashboard/{dashboard.name}",
        }
    except Exception as exc:
        job.status = "Failed"
        job.finished_at = now_datetime()
        job.error_message = str(exc)[:500]
        job.save(ignore_permissions=True)
        if dataset:
            dataset.status = "Failed"
            dataset.save(ignore_permissions=True)
        raise


def unique_dataset_name(base):
    base = (base or "Dataset").strip()[:120]
    name = base
    counter = 2
    while frappe.db.exists("BI Dataset", {"dataset_name": name}):
        name = f"{base} {counter}"
        counter += 1
    return name


@frappe.whitelist()
def get_datasets(search=None, status=None):
    ensure_authenticated()
    filters = {}
    if status:
        filters["status"] = status
    if not is_admin():
        filters["owner"] = frappe.session.user
    or_filters = {}
    if search:
        or_filters = {"dataset_name": ["like", f"%{search}%"], "description": ["like", f"%{search}%"]}

    rows = frappe.get_list(
        "BI Dataset",
        filters=filters,
        or_filters=or_filters,
        fields=[
            "name",
            "dataset_name",
            "status",
            "owner",
            "row_count",
            "column_count",
            "imported_at",
            "suggested_dashboard",
            "modified",
        ],
        order_by="modified desc",
    )
    return enrich_favorites(rows, "BI Dataset")


@frappe.whitelist()
def get_dataset_detail(dataset_name, start=0, page_length=50, search=None, order_by=None, order_dir="asc"):
    dataset = ensure_dataset_access(dataset_name)
    rows = get_clean_rows(dataset, int(start), int(page_length), search, order_by, order_dir)
    return {
        "dataset": dataset.as_dict(),
        "columns": get_dataset_columns(dataset.name),
        "cleaned_data": rows,
        "kpis": get_dataset_kpis(dataset.name),
        "charts": get_dataset_charts(dataset.name),
        "suggested_dashboard": dataset.suggested_dashboard,
        "is_favorite": is_favorite("BI Dataset", dataset.name),
    }


@frappe.whitelist()
def rename_dataset(dataset_name, new_name, description=None, tags=None):
    dataset = ensure_dataset_access(dataset_name, write=True)
    dataset.dataset_name = new_name.strip()
    if description is not None:
        dataset.description = description
    if tags is not None:
        dataset.tags = tags
    dataset.save()
    return {"name": dataset.name, "dataset_name": dataset.dataset_name}


@frappe.whitelist()
def export_clean_dataset(dataset_name):
    return export_clean_dataset_file(dataset_name)


@frappe.whitelist()
def delete_dataset(dataset_name):
    dataset = ensure_dataset_access(dataset_name, write=True)
    delete_dataset_cascade(dataset.name)
    return {"deleted": True}


@frappe.whitelist()
def get_dataset_kpis(dataset_name):
    dataset = ensure_dataset_access(dataset_name)
    rows = frappe.get_all(
        "BI KPI Definition",
        filters={"dataset": dataset.name},
        fields=["name", "label", "source_column", "calculation_type", "format_type", "display_order"],
        order_by="display_order asc",
    )
    for row in rows:
        row["value"] = get_kpi_value(dataset, {"value_field": row.source_column, "calculation_type": row.calculation_type})
    return rows


@frappe.whitelist()
def get_dataset_charts(dataset_name):
    dataset = ensure_dataset_access(dataset_name)
    rows = frappe.get_all(
        "BI Chart Definition",
        filters={"dataset": dataset.name},
        fields=[
            "name",
            "title",
            "chart_type",
            "category_field",
            "value_field",
            "secondary_value_field",
            "calculation_type",
            "top_n",
            "display_order",
        ],
        order_by="display_order asc",
    )
    for row in rows:
        row["data"] = build_chart_data(dataset, row)
    return rows


@frappe.whitelist()
def get_suggested_dashboard(dataset_name):
    dataset = ensure_dataset_access(dataset_name)
    if not dataset.suggested_dashboard:
        frappe.throw(_("Aucun dashboard suggéré n'est disponible pour ce dataset."))
    return frappe.get_doc("BI Dashboard", dataset.suggested_dashboard).as_dict()


def enrich_favorites(rows, reference_doctype):
    favorite_names = set(
        frappe.get_all(
            "BI Favorite",
            filters={"user": frappe.session.user, "reference_doctype": reference_doctype},
            pluck="reference_name",
        )
    )
    for row in rows:
        row["is_favorite"] = row.name in favorite_names
    return rows


def is_favorite(reference_doctype, reference_name):
    return bool(
        frappe.db.exists(
            "BI Favorite",
            {"user": frappe.session.user, "reference_doctype": reference_doctype, "reference_name": reference_name},
        )
    )
