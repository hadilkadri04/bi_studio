"""Build validated dashboard.v1 definitions from a small AI intent.

The LLM is intentionally kept away from the final renderer contract. It may only
suggest intent fields; this module chooses safe columns and creates the strict
dashboard.v1 object that the backend validates before rendering.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

from bi_studio.utils.json_schema import (
    ALLOWED_WIDGET_TYPES,
    DASHBOARD_SCHEMA_VERSION,
    LAYOUT_COLUMNS,
    LAYOUT_ROW_HEIGHT,
)

INTENT_KEYS = {
    "title",
    "business_angle",
    "kpis",
    "dimensions",
    "chart_types",
    "important_columns",
    "priorities",
    "preferred_widgets",
    "main_metric",
    "main_dimension",
    "date_column",
    "filters",
    "table_columns",
}


def parse_dashboard_intent(raw_text: str) -> dict[str, Any]:
    """Parse a legacy small intent JSON. Invalid intent simply means fallback."""
    text = (raw_text or "").strip()
    if not text:
        return {}
    try:
        payload = json.loads(text)
    except Exception:
        return {}
    if isinstance(payload, dict) and set(payload).issubset({"error", "raw"}) and isinstance(payload.get("raw"), str):
        return parse_dashboard_intent(payload["raw"])
    if not isinstance(payload, dict):
        return {}
    return {str(key): value for key, value in payload.items() if key in INTENT_KEYS}


def build_dashboard_definition_from_intent(
    intent: dict[str, Any] | None,
    dataset_schema: dict[str, Any],
    *,
    fallback_title: str = "Dashboard",
) -> dict[str, Any]:
    """Create the final dashboard.v1 definition from AI intent + dataset schema."""
    columns = _column_index(dataset_schema)
    normalized = normalize_dashboard_intent(intent or {}, columns, fallback_title=fallback_title)

    widgets: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    def add_widget(widget: dict[str, Any], priority: int) -> None:
        widget["id"] = _unique_id(widget["id"], used_ids)
        widget["_priority"] = priority
        used_ids.add(widget["id"])
        widgets.append(widget)

    first_column = _first_column(columns)
    metric = normalized.get("main_metric")
    dimension = normalized.get("main_dimension")
    date_column = normalized.get("date_column")
    preferred_widgets = set(normalized.get("preferred_widgets") or [])
    table_columns = normalized.get("table_columns") or list(columns)[:8]
    priorities = normalized.get("priorities") or {}

    if "filter" in preferred_widgets and dimension:
        add_widget({
            "id": f"{dimension}_filter",
            "type": "filter",
            "title": f"Filtre {_label(columns[dimension])}",
            "data": {"source": "main", "metric": dimension},
        }, _priority_for(priorities, "filter", 5))

    if "kpi_card" in preferred_widgets and (metric or first_column):
        if metric:
            format_spec = _format_for_metric(metric, columns[metric])
            add_widget({
                "id": f"total_{metric}",
                "type": "kpi_card",
                "title": f"Total {_label(columns[metric])}",
                "data": {"source": "main", "metric": metric, "aggregation": "sum"},
                "format": format_spec,
            }, _priority_for(priorities, "kpi_card", 10))
        else:
            add_widget({
                "id": "row_count",
                "type": "kpi_card",
                "title": "Nombre de lignes",
                "data": {"source": "main", "metric": first_column, "aggregation": "count"},
                "format": {"type": "number", "decimals": 0},
            }, _priority_for(priorities, "kpi_card", 10))

    if "bar_chart" in preferred_widgets and dimension and metric:
        add_widget({
            "id": f"{metric}_by_{dimension}",
            "type": "bar_chart",
            "title": f"{_label(columns[metric])} par {_label(columns[dimension])}",
            "data": {"source": "main", "x": dimension, "y": metric, "aggregation": "sum"},
            "options": {"orientation": "vertical", "show_legend": True, "stacked": False},
        }, _priority_for(priorities, "bar_chart", 20))

    if "line_chart" in preferred_widgets and date_column and metric:
        add_widget({
            "id": f"{metric}_trend",
            "type": "line_chart",
            "title": f"Évolution {_label(columns[metric])}",
            "data": {"source": "main", "x": date_column, "y": metric, "aggregation": "sum"},
            "options": {"show_legend": True},
        }, _priority_for(priorities, "line_chart", 30))

    if "pie_chart" in preferred_widgets and dimension and metric:
        add_widget({
            "id": f"{metric}_share_by_{dimension}",
            "type": "pie_chart",
            "title": f"Répartition {_label(columns[metric])} par {_label(columns[dimension])}",
            "data": {"source": "main", "category": dimension, "value": metric, "aggregation": "sum"},
            "options": {"show_legend": True},
        }, _priority_for(priorities, "pie_chart", 40))

    if ("data_table" in preferred_widgets or not widgets) and table_columns:
        add_widget({
            "id": "details_table",
            "type": "data_table",
            "title": "Détails",
            "data": {"source": "main", "columns": table_columns, "limit": 100},
        }, _priority_for(priorities, "data_table", 90))

    widgets = _apply_auto_layout(widgets)

    return {
        "schema_version": DASHBOARD_SCHEMA_VERSION,
        "title": normalized["title"],
        "layout": {"columns": LAYOUT_COLUMNS, "row_height": LAYOUT_ROW_HEIGHT},
        "widgets": widgets,
    }


def normalize_dashboard_intent(
    intent: dict[str, Any],
    columns: dict[str, dict[str, Any]],
    *,
    fallback_title: str,
) -> dict[str, Any]:
    lookup = _column_lookup(columns)
    intent = _normalize_intent_aliases(intent)
    preferred = [
        widget
        for widget in _as_string_list(intent.get("preferred_widgets"))
        if widget in ALLOWED_WIDGET_TYPES
    ]
    if not preferred:
        preferred = ["kpi_card", "bar_chart", "line_chart", "pie_chart", "data_table"]

    main_metric = _resolve_column(intent.get("main_metric"), columns, lookup)
    if not main_metric or not _is_numeric(columns.get(main_metric, {})):
        main_metric = _first_numeric(columns)

    main_dimension = _resolve_column(intent.get("main_dimension"), columns, lookup)
    if not main_dimension or not _is_categorical(columns.get(main_dimension, {})):
        main_dimension = _first_categorical(columns)

    date_column = _resolve_column(intent.get("date_column"), columns, lookup)
    if not date_column or not _is_date(columns.get(date_column, {})):
        date_column = _first_date(columns)

    table_columns = []
    for column in _as_string_list(intent.get("table_columns")):
        resolved = _resolve_column(column, columns, lookup)
        if resolved and resolved not in table_columns:
            table_columns.append(resolved)
    if not table_columns:
        table_columns = _default_table_columns(columns, main_metric, main_dimension, date_column)

    return {
        "title": _clean_title(intent.get("title") or fallback_title),
        "preferred_widgets": preferred,
        "main_metric": main_metric,
        "main_dimension": main_dimension,
        "date_column": date_column,
        "filters": [
            col
            for col in (_resolve_column(value, columns, lookup) for value in _as_string_list(intent.get("filters")))
            if col and col in columns
        ],
        "table_columns": table_columns,
        "priorities": _parse_priorities(intent.get("priorities")),
    }


def _normalize_intent_aliases(intent: dict[str, Any]) -> dict[str, Any]:
    """Map Gemini's business-facing choices to the existing safe intent fields."""
    normalized = dict(intent or {})

    if not normalized.get("title") and normalized.get("business_angle"):
        normalized["title"] = normalized["business_angle"]

    if not normalized.get("main_metric"):
        kpis = _as_string_list(normalized.get("kpis"))
        if kpis:
            normalized["main_metric"] = kpis[0]

    if not normalized.get("main_dimension"):
        dimensions = _as_string_list(normalized.get("dimensions"))
        if dimensions:
            normalized["main_dimension"] = dimensions[0]

    if not normalized.get("table_columns"):
        important = _as_string_list(normalized.get("important_columns"))
        if important:
            normalized["table_columns"] = important

    if not normalized.get("preferred_widgets"):
        widgets = []
        for chart_type in _as_string_list(normalized.get("chart_types")):
            mapped = _chart_type_to_widget(chart_type)
            if mapped and mapped not in widgets:
                widgets.append(mapped)
        if widgets:
            normalized["preferred_widgets"] = ["kpi_card", *widgets, "data_table"]

    return normalized


def _parse_priorities(value: Any) -> dict[str, int]:
    priorities: dict[str, int] = {}
    if not isinstance(value, list):
        return priorities
    for row in value:
        if not isinstance(row, dict):
            continue
        key = _priority_key(row.get("item") or row.get("widget") or row.get("type"))
        if not key:
            continue
        try:
            priority = int(row.get("priority"))
        except Exception:
            continue
        if priority > 0:
            priorities[key] = priority
    return priorities


def _priority_for(priorities: dict[str, int], widget_type: str, fallback: int) -> int:
    return int(priorities.get(_priority_key(widget_type), fallback))


def _priority_key(value: Any) -> str:
    text = _lookup_key(value)
    return _chart_type_to_widget(text) or text.replace(" ", "_")


def _apply_auto_layout(widgets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(
        widgets,
        key=lambda widget: (
            int(widget.get("_priority") or 999),
            _type_rank(widget.get("type")),
            str(widget.get("id") or ""),
        ),
    )

    laid_out: list[dict[str, Any]] = []
    cursor_x = 0
    cursor_y = 0
    row_height = 0

    for widget in ordered:
        width, height = _widget_size(widget.get("type"))
        if cursor_x and cursor_x + width > LAYOUT_COLUMNS:
            cursor_x = 0
            cursor_y += row_height
            row_height = 0

        widget["position"] = {"x": cursor_x, "y": cursor_y, "w": width, "h": height}
        widget.pop("_priority", None)
        laid_out.append(widget)

        cursor_x += width
        row_height = max(row_height, height)
        if cursor_x >= LAYOUT_COLUMNS:
            cursor_x = 0
            cursor_y += row_height
            row_height = 0

    return laid_out


def _widget_size(widget_type: Any) -> tuple[int, int]:
    if widget_type == "filter":
        return 3, 1
    if widget_type == "kpi_card":
        return 3, 2
    if widget_type == "data_table":
        return 12, 5
    return 6, 4


def _type_rank(widget_type: Any) -> int:
    return {
        "filter": 0,
        "kpi_card": 1,
        "bar_chart": 2,
        "line_chart": 3,
        "pie_chart": 4,
        "data_table": 5,
    }.get(str(widget_type), 99)


def _chart_type_to_widget(value: Any) -> str | None:
    text = _lookup_key(value)
    mapping = {
        "bar": "bar_chart",
        "bar chart": "bar_chart",
        "column": "bar_chart",
        "line": "line_chart",
        "line chart": "line_chart",
        "trend": "line_chart",
        "pie": "pie_chart",
        "pie chart": "pie_chart",
        "donut": "pie_chart",
        "table": "data_table",
        "data table": "data_table",
        "filter": "filter",
        "kpi": "kpi_card",
        "kpi card": "kpi_card",
    }
    return mapping.get(text)


def _column_index(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    columns = schema.get("columns") if isinstance(schema, dict) else None
    if not isinstance(columns, list):
        return {}
    index: dict[str, dict[str, Any]] = {}
    for column in columns:
        if isinstance(column, dict) and column.get("name"):
            index[str(column["name"])] = column
    return index


def _column_lookup(columns: dict[str, dict[str, Any]]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for name, column in columns.items():
        for value in (name, column.get("label"), column.get("original_name")):
            key = _lookup_key(value)
            if key:
                lookup[key] = name
    return lookup


def _resolve_column(value: Any, columns: dict[str, dict[str, Any]], lookup: dict[str, str]) -> str | None:
    if not value:
        return None
    text = str(value)
    if text in columns:
        return text
    return lookup.get(_lookup_key(text))


def _lookup_key(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = "".join(
        char for char in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(char)
    )
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _as_string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item]
    return []


def _clean_title(value: Any) -> str:
    title = str(value or "Dashboard").strip()
    return title[:120] or "Dashboard"


def _semantic(column: dict[str, Any]) -> str:
    return str(column.get("semantic_type") or column.get("semantic_role") or "").lower().strip()


def _detected_type(column: dict[str, Any]) -> str:
    return str(column.get("type") or column.get("detected_type") or "").lower().strip()


def _is_numeric(column: dict[str, Any]) -> bool:
    return _semantic(column) == "measure" or _detected_type(column) in {"number", "currency"}


def _is_date(column: dict[str, Any]) -> bool:
    return _semantic(column) in {"date", "datetime"} or _detected_type(column) in {"date", "datetime"}


def _is_categorical(column: dict[str, Any]) -> bool:
    return _semantic(column) in {"dimension", "attribute", "identifier"} or _detected_type(column) in {
        "category",
        "text",
        "identifier",
        "boolean",
    }


def _first_column(columns: dict[str, dict[str, Any]]) -> str | None:
    return next(iter(columns), None)


def _first_numeric(columns: dict[str, dict[str, Any]]) -> str | None:
    for name, column in columns.items():
        if _is_numeric(column):
            return name
    return None


def _first_categorical(columns: dict[str, dict[str, Any]]) -> str | None:
    for name, column in columns.items():
        if _is_categorical(column):
            return name
    return None


def _first_date(columns: dict[str, dict[str, Any]]) -> str | None:
    for name, column in columns.items():
        if _is_date(column):
            return name
    return None


def _default_table_columns(
    columns: dict[str, dict[str, Any]],
    main_metric: str | None,
    main_dimension: str | None,
    date_column: str | None,
) -> list[str]:
    ordered = [col for col in (date_column, main_dimension, main_metric) if col]
    for name in columns:
        if name not in ordered:
            ordered.append(name)
    return ordered[:8]


def _label(column: dict[str, Any]) -> str:
    return str(column.get("label") or column.get("name") or "").replace("_", " ").strip()


def _format_for_metric(name: str, column: dict[str, Any]) -> dict[str, Any]:
    text = f"{name} {_label(column)}".lower()
    if _detected_type(column) == "currency" or any(marker in text for marker in ("revenue", "salary", "amount", "montant", "prix", "ca")):
        return {"type": "currency", "currency": "EUR", "decimals": 2}
    return {"type": "number", "decimals": 2}


def _unique_id(raw: Any, used: set[str]) -> str:
    base = _snake_id(raw)
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    return candidate


def _snake_id(value: Any) -> str:
    text = _lookup_key(value).replace(" ", "_")
    text = re.sub(r"[^a-z0-9_]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text or not re.match(r"^[a-z]", text):
        text = f"widget_{text}" if text else "widget"
    return text
