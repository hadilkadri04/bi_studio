import math

import frappe
from frappe import _

from bi_studio.config import DEFAULT_TOP_N, SUPPORTED_CALCULATIONS
from bi_studio.services.naming import quote_identifier
from bi_studio.services.serialization import from_json
from bi_studio.services.warehouse import ensure_clean_table_exists


def get_dataset_columns(dataset_name):
    columns = frappe.get_all(
        "BI Dataset Column",
        filters={"parent": dataset_name, "parenttype": "BI Dataset"},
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
            "display_order",
        ],
        order_by="display_order asc",
    )
    for column in columns:
        column["sample_values"] = from_json(column.pop("sample_values_json", None), [])
    return columns


def validate_column(dataset_doc, column_name, allow_empty=False):
    if allow_empty and not column_name:
        return None
    allowed = {column["column_name"] for column in get_dataset_columns(dataset_doc.name)}
    if column_name not in allowed:
        frappe.throw(_("Champ invalide pour ce dataset."))
    return column_name


def calculation_sql(calculation_type, value_field):
    calculation = SUPPORTED_CALCULATIONS.get(calculation_type or "Total", "SUM")
    if calculation == "COUNT":
        return "COUNT(*)" if not value_field else f"COUNT({quote_identifier(value_field)})"
    if calculation == "COUNT DISTINCT":
        return f"COUNT(DISTINCT {quote_identifier(value_field)})"
    return f"{calculation}({quote_identifier(value_field)})"


def get_kpi_value(dataset_doc, widget):
    ensure_clean_table_exists(dataset_doc)
    value_field = widget.get("value_field") or widget.get("value")
    calculation_type = widget.get("calculation_type") or "Total"
    if calculation_type not in {"Nombre"}:
        validate_column(dataset_doc, value_field)
    agg = calculation_sql(calculation_type, value_field)
    result = frappe.db.sql(
        f"SELECT {agg} AS value FROM {quote_identifier(dataset_doc.clean_table)}",
        as_dict=True,
    )[0]
    return result.value or 0


def get_chart_data(dataset_doc, widget):
    ensure_clean_table_exists(dataset_doc)
    chart_type = widget.get("chart_type") or widget.get("type") or "Bar"
    if chart_type == "Histogram":
        return get_histogram_data(dataset_doc, widget)
    if chart_type == "KPI Card":
        return {"value": get_kpi_value(dataset_doc, widget)}

    category_field = widget.get("category_field")
    value_field = widget.get("value_field")
    calculation_type = widget.get("calculation_type") or "Total"
    top_n = int(widget.get("top_n") or DEFAULT_TOP_N)

    validate_column(dataset_doc, category_field)
    if calculation_type != "Nombre":
        validate_column(dataset_doc, value_field)

    agg = calculation_sql(calculation_type, value_field)
    order_clause = (
        f"ORDER BY {quote_identifier(category_field)} ASC"
        if _is_date_column(dataset_doc.name, category_field)
        else "ORDER BY value DESC"
    )
    rows = frappe.db.sql(
        f"""
        SELECT {quote_identifier(category_field)} AS label, {agg} AS value
        FROM {quote_identifier(dataset_doc.clean_table)}
        WHERE {quote_identifier(category_field)} IS NOT NULL
        GROUP BY {quote_identifier(category_field)}
        {order_clause}
        LIMIT %s
        """,
        (top_n,),
        as_dict=True,
    )
    return {"labels": [str(row.label) for row in rows], "values": [float(row.value or 0) for row in rows]}


def get_histogram_data(dataset_doc, widget):
    ensure_clean_table_exists(dataset_doc)
    value_field = widget.get("value_field")
    validate_column(dataset_doc, value_field)
    rows = frappe.db.sql(
        f"SELECT {quote_identifier(value_field)} AS value FROM {quote_identifier(dataset_doc.clean_table)} "
        f"WHERE {quote_identifier(value_field)} IS NOT NULL",
        as_dict=True,
    )
    values = [float(row.value) for row in rows if row.value is not None]
    if not values:
        return {"labels": [], "values": []}

    bucket_count = min(10, max(4, int(math.sqrt(len(values)))))
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        return {"labels": [str(minimum)], "values": [len(values)]}

    width = (maximum - minimum) / bucket_count
    buckets = [0] * bucket_count
    for value in values:
        index = min(bucket_count - 1, int((value - minimum) / width))
        buckets[index] += 1

    labels = [f"{minimum + i * width:.2f} - {minimum + (i + 1) * width:.2f}" for i in range(bucket_count)]
    return {"labels": labels, "values": buckets}


def _is_date_column(dataset_name, column_name):
    return bool(
        frappe.db.get_value(
            "BI Dataset Column",
            {"parent": dataset_name, "column_name": column_name, "is_date": 1},
            "name",
        )
    )


def get_clean_rows(dataset_doc, start=0, page_length=50, search=None, order_by=None, order_dir="asc"):
    ensure_clean_table_exists(dataset_doc)
    columns = get_dataset_columns(dataset_doc.name)
    fields = [column["column_name"] for column in columns]
    if not fields:
        return {"columns": columns, "rows": [], "total": 0}
    where = ""
    params = []
    if search:
        clauses = [f"CAST({quote_identifier(field)} AS CHAR) LIKE %s" for field in fields]
        where = "WHERE " + " OR ".join(clauses)
        params.extend([f"%{search}%"] * len(fields))

    order = ""
    if order_by in fields:
        direction = "DESC" if str(order_dir).lower() == "desc" else "ASC"
        order = f"ORDER BY {quote_identifier(order_by)} {direction}"

    rows = frappe.db.sql(
        f"SELECT {', '.join(quote_identifier(field) for field in fields)} "
        f"FROM {quote_identifier(dataset_doc.clean_table)} {where} {order} LIMIT %s OFFSET %s",
        (*params, int(page_length), int(start)),
        as_dict=True,
    )
    total = frappe.db.sql(f"SELECT COUNT(*) AS total FROM {quote_identifier(dataset_doc.clean_table)}", as_dict=True)[0].total
    return {"columns": columns, "rows": rows, "total": total}
