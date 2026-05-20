"""Gemini adapter for dashboard intent generation.

Gemini receives enriched column_metadata + user_intent and returns a small
business-facing intent: KPIs, dimensions, chart types, title, business angle,
and important columns. The backend converts that intent into dashboard.v1.

Fallback: if Gemini fails or returns an invalid spec, the backend builds
a deterministic dashboard from a small intent (legacy behaviour preserved).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any

import frappe
from frappe.utils import now_datetime

from bi_studio.config import (
    GEMINI_API_KEY_ENV,
    GEMINI_MODEL,
    GEMINI_SITE_CONFIG_KEY,
    GOOGLE_API_KEY_ENV,
)
from bi_studio.utils.dashboard_intent import parse_dashboard_intent

PROMPT_CHAR_LIMIT = 14_000
GEMINI_API_VERSION = "v1beta"
GEMINI_TIMEOUT_SECONDS = 300

SYSTEM_MESSAGE = (
    "Tu es un analyste BI. Choisis les meilleurs KPIs, dimensions, types de graphiques, "
    "titres, angle business et colonnes importantes pour un dashboard.\n"
    "Retourne UNIQUEMENT un JSON brut valide, sans markdown ni explication.\n"
    "N'utilise que les colonnes listees dans COLONNES DISPONIBLES.\n"
    "Ne calcule jamais de valeurs finales: le backend calcule les sommes, moyennes et counts."
)

INTENT_RESPONSE_SCHEMA = {
    "type": "object",
    "description": "Business BI dashboard intent. Backend converts this to dashboard.v1.",
    "properties": {
        "title": {
            "type": "string",
            "description": "Short dashboard title in the user's business language.",
        },
        "business_angle": {
            "type": "string",
            "description": "The main business question or decision this dashboard should support.",
        },
        "kpis": {
            "type": "array",
            "description": "Numeric column names that should become KPI cards or measures.",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 6,
        },
        "dimensions": {
            "type": "array",
            "description": "Categorical column names used to group or filter the analysis.",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 6,
        },
        "chart_types": {
            "type": "array",
            "description": "Business chart families to use.",
            "items": {"type": "string", "enum": ["bar", "line", "pie", "table"]},
            "minItems": 1,
            "maxItems": 4,
        },
        "main_metric": {
            "type": "string",
            "description": "Single best numeric column name for the main analysis.",
        },
        "main_dimension": {
            "type": "string",
            "description": "Single best categorical column name for grouping the main metric.",
        },
        "date_column": {
            "type": "string",
            "description": "Best date column name for trends, or an empty string if none exists.",
        },
        "important_columns": {
            "type": "array",
            "description": "Column names that matter most for table/detail context.",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 10,
        },
        "preferred_widgets": {
            "type": "array",
            "description": "Exact backend widget types to request.",
            "items": {
                "type": "string",
                "enum": ["kpi_card", "bar_chart", "line_chart", "pie_chart", "data_table", "filter"],
            },
            "minItems": 1,
            "maxItems": 6,
        },
        "priorities": {
            "type": "array",
            "description": "Optional display priority. Lower number means earlier in the dashboard. Do not provide x/y positions.",
            "items": {
                "type": "object",
                "properties": {
                    "item": {
                        "type": "string",
                        "description": "Widget type or chart family, e.g. kpi_card, bar_chart, line_chart, pie_chart, data_table, filter.",
                    },
                    "priority": {
                        "type": "integer",
                        "description": "Display order priority, where 1 is most important.",
                        "minimum": 1,
                        "maximum": 20,
                    },
                },
                "required": ["item", "priority"],
            },
            "maxItems": 6,
        },
        "table_columns": {
            "type": "array",
            "description": "Exact column names to show in the detail table.",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 10,
        },
        "reasoning": {
            "type": "array",
            "description": "Brief reasons for the selected KPIs, dimensions, and chart types.",
            "items": {"type": "string"},
            "maxItems": 4,
        },
    },
    "required": ["title", "business_angle", "kpis", "dimensions", "chart_types", "important_columns"],
}

_INTENT_FORMAT = """\
FORMAT OBLIGATOIRE :
{
  "title": "Titre business du dashboard",
  "business_angle": "Question metier principale",
  "kpis": ["colonne_mesure_1", "colonne_mesure_2"],
  "dimensions": ["colonne_dimension_1"],
  "chart_types": ["bar", "line", "pie"],
  "main_metric": "colonne_mesure_principale",
  "main_dimension": "colonne_dimension_principale",
  "date_column": "colonne_date_ou_vide",
  "important_columns": ["colonne_1", "colonne_2", "colonne_3"],
  "preferred_widgets": ["kpi_card", "bar_chart", "line_chart", "data_table"],
  "priorities": [{"item": "kpi_card", "priority": 1}, {"item": "bar_chart", "priority": 2}],
  "table_columns": ["colonne_1", "colonne_2", "colonne_3"],
  "reasoning": ["Pourquoi ces colonnes sont utiles"]
}"""

_INTENT_RULES = """\
REGLES STRICTES :
1. Utilise UNIQUEMENT les colonnes listees dans COLONNES DISPONIBLES.
2. kpis/main_metric doivent etre numeriques si possible.
3. dimensions/main_dimension doivent etre categorielles si possible.
4. date_column doit etre une vraie colonne date si elle existe, sinon "".
5. chart_types autorises : bar, line, pie, table.
6. preferred_widgets autorises : kpi_card, bar_chart, line_chart, pie_chart, data_table, filter.
7. Choisis l'angle business le plus utile selon les colonnes et les objectifs utilisateur.
8. priorities indique seulement l'ordre d'importance ; ne genere jamais x/y/w/h.
9. Ne genere pas de layout, positions, valeurs calculees, ni dashboard.v1."""


def _truncate_text(value: Any, max_chars: int) -> str:
    text = str(value or "")
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 16] + "\n...[tronque]"


def _columns_with_types(schema: dict[str, Any]) -> list[dict[str, Any]]:
    columns = schema.get("columns") if isinstance(schema, dict) else []
    out: list[dict[str, Any]] = []
    for col in columns or []:
        if not isinstance(col, dict):
            continue
        entry: dict[str, Any] = {
            "name": col.get("name"),
            "type": col.get("type") or col.get("detected_type"),
            "semantic_type": col.get("semantic_type"),
            "label": col.get("label"),
        }
        for stat in ("min", "max", "avg", "unique_count", "date_min", "date_max"):
            if col.get(stat) is not None:
                entry[stat] = col[stat]
        if col.get("sample_values"):
            entry["sample_values"] = col["sample_values"][:5]
        out.append(entry)
    return out


def _column_lines(columns: list[dict[str, Any]]) -> list[str]:
    lines = []
    for col in columns:
        parts = [
            f"- {_truncate_text(col.get('name'), 60)}",
            f"type={_truncate_text(col.get('type'), 20)}",
            f"semantic={_truncate_text(col.get('semantic_type'), 20)}",
        ]
        if col.get("label"):
            parts.append(f"label={_truncate_text(col['label'], 50)}")
        stats = []
        for stat in ("min", "max", "avg"):
            if col.get(stat) is not None:
                stats.append(f"{stat}={col[stat]}")
        if col.get("unique_count") is not None:
            stats.append(f"unique={col['unique_count']}")
        if col.get("sample_values"):
            vals = ", ".join(str(v) for v in col["sample_values"][:3])
            stats.append(f"samples=[{vals}]")
        if stats:
            parts.append(f"[{', '.join(stats)}]")
        lines.append(" | ".join(parts))
    return lines


def _bounded_lines(lines: list[str], max_chars: int) -> str:
    kept: list[str] = []
    used = 0
    for line in lines:
        line_len = len(line) + 1
        if kept and used + line_len > max_chars:
            break
        kept.append(line if line_len <= max_chars else _truncate_text(line, max_chars))
        used += min(line_len, max_chars)
    omitted = max(len(lines) - len(kept), 0)
    if omitted:
        kept.append(f"... {omitted} colonnes omises (limite de taille atteinte).")
    return "\n".join(kept)


def _user_intent_section(user_intent: dict[str, Any] | None) -> str:
    if not user_intent:
        return ""
    parts: list[str] = ["OBJECTIFS UTILISATEUR :"]
    goals = user_intent.get("analysis_goals")
    if goals:
        parts.append(f"  Axes d'analyse : {', '.join(str(g) for g in goals)}")
    kpis = user_intent.get("preferred_kpis")
    if kpis:
        parts.append(f"  KPIs souhaites : {', '.join(str(k) for k in kpis)}")
    dims = user_intent.get("preferred_dimensions")
    if dims:
        parts.append(f"  Dimensions preferees : {', '.join(str(d) for d in dims)}")
    vizs = user_intent.get("preferred_visualizations")
    if vizs:
        parts.append(f"  Visualisations preferees : {', '.join(str(v) for v in vizs)}")
    return "\n".join(parts)


def _build_dashboard_prompt(
    metadata: dict[str, Any],
    columns_with_types: list[dict[str, Any]],
    user_intent: dict[str, Any] | None,
) -> str:
    intent_section = _user_intent_section(user_intent)
    prefix = (
        f"Choisis l'intention analytique pour construire un dashboard BI.\n\n"
        f"SOURCE : {metadata['data_source_name']}\n"
        f"TITRE SUGGERE : {metadata['dashboard_objective']}\n"
        f"LIGNES : {metadata['row_count']}  |  QUALITE : {metadata['quality_score']}/100\n"
    )
    if intent_section:
        prefix += f"\n{intent_section}\n"

    suffix = f"\nCOLONNES DISPONIBLES :\n{{columns}}\n\n{_INTENT_RULES}\n\n{_INTENT_FORMAT}"
    col_budget = max(
        PROMPT_CHAR_LIMIT - len(prefix) - len(suffix.replace("{columns}", "")) - 200,
        800,
    )
    col_text = _bounded_lines(_column_lines(columns_with_types), col_budget)
    full = prefix + suffix.replace("{columns}", col_text)
    return _truncate_text(full, PROMPT_CHAR_LIMIT)


def build_gemini_dashboard_prompt(
    clean_dataset_doc: Any,
    user_intent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the prompt sent to Gemini asking for a structured dashboard intent."""
    schema = json.loads(clean_dataset_doc.schema_json or "{}")
    metadata = {
        "dataset_title": clean_dataset_doc.dataset_title,
        "data_source_name": "main",
        "dashboard_objective": clean_dataset_doc.dataset_title or "Creer un dashboard utile pour ce jeu de donnees.",
        "row_count": int(clean_dataset_doc.row_count or 0),
        "column_count": int(clean_dataset_doc.column_count or 0),
        "quality_score": float(clean_dataset_doc.quality_score or 0),
    }
    columns_with_types = _columns_with_types(schema)
    return {
        "system": SYSTEM_MESSAGE,
        "user": _build_dashboard_prompt(metadata, columns_with_types, user_intent),
        "metadata": metadata,
        "schema": schema,
        "columns_with_types": columns_with_types,
        "user_intent": user_intent or {},
        "response_schema": INTENT_RESPONSE_SCHEMA,
    }


def _safe_now_datetime():
    try:
        return now_datetime()
    except Exception:
        return datetime.now()


def _get_api_key() -> str:
    key = (
        os.environ.get(GOOGLE_API_KEY_ENV)
        or os.environ.get(GEMINI_API_KEY_ENV)
        or getattr(frappe.conf, "google_api_key", None)
        or frappe.conf.get("google_api_key")
        or getattr(frappe.conf, GEMINI_SITE_CONFIG_KEY, None)
        or frappe.conf.get(GEMINI_SITE_CONFIG_KEY)
    )
    if not key:
        raise RuntimeError(
            "Cle API Gemini introuvable. Configure GOOGLE_API_KEY ou GEMINI_API_KEY "
            "dans l'environnement, ou gemini_api_key dans site_config.json."
        )
    return str(key)


def _extract_text(response_payload: dict[str, Any]) -> str:
    candidates = response_payload.get("candidates") or []
    parts = []
    for candidate in candidates:
        content = candidate.get("content") or {}
        for part in content.get("parts") or []:
            if part.get("text"):
                parts.append(str(part["text"]))
    return "\n".join(parts).strip()


def _call_gemini_generate_content(prompt_payload: dict[str, Any], model: str) -> dict[str, Any]:
    api_key = _get_api_key()
    model_path = urllib.parse.quote(model, safe="")
    url = (
        f"https://generativelanguage.googleapis.com/{GEMINI_API_VERSION}/models/"
        f"{model_path}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    )
    body = {
        "systemInstruction": {"parts": [{"text": prompt_payload["system"]}]},
        "contents": [{"role": "user", "parts": [{"text": prompt_payload["user"]}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseSchema": prompt_payload.get("response_schema") or INTENT_RESPONSE_SCHEMA,
        },
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API HTTP {exc.code}: {detail[:1000]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Gemini API indisponible: {exc}") from exc


def _persist_spec(
    prompt_payload: dict[str, Any],
    clean_dataset_doc: Any,
    import_doc: Any | None,
    *,
    raw_text: str,
    response_json: dict[str, Any],
    model: str,
    provider: str = "Gemini",
) -> Any:
    spec_doc = frappe.new_doc("BI AI Dashboard Spec")
    spec_doc.source_import = import_doc.name if import_doc else None
    spec_doc.clean_dataset = clean_dataset_doc.name
    spec_doc.provider = provider
    spec_doc.model = model
    spec_doc.created_on = _safe_now_datetime()
    spec_doc.prompt_json = json.dumps(prompt_payload, ensure_ascii=False, default=str)
    spec_doc.response_json = json.dumps(response_json, ensure_ascii=False, default=str)
    spec_doc.raw_response_text = raw_text[:50_000]
    spec_doc.validation_status = "Pending"
    spec_doc.insert(ignore_permissions=True)
    frappe.db.commit()
    return spec_doc


def call_gemini_dashboard_generation(
    prompt_payload: dict[str, Any],
    clean_dataset_doc: Any,
    import_doc: Any | None = None,
    model: str = GEMINI_MODEL,
) -> tuple[Any, dict[str, Any]]:
    """Ask Gemini for a structured dashboard intent and persist the raw response."""
    response = _call_gemini_generate_content(prompt_payload, model)
    raw_text = _extract_text(response)

    try:
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict):
            parsed = {}
    except Exception:
        parsed = parse_dashboard_intent(raw_text) or {}
    if not parsed:
        raise RuntimeError("Gemini a retourne une reponse vide ou non JSON.")

    response_model = response.get("modelVersion") or model
    spec_doc = _persist_spec(
        prompt_payload,
        clean_dataset_doc,
        import_doc,
        raw_text=raw_text,
        response_json=parsed,
        model=response_model,
    )
    return spec_doc, parsed


def create_fallback_dashboard_spec(
    prompt_payload: dict[str, Any],
    clean_dataset_doc: Any,
    import_doc: Any | None = None,
    *,
    reason: str = "",
) -> tuple[Any, dict[str, Any]]:
    """Persist an empty response so the backend builds a deterministic dashboard."""
    raw_text = json.dumps(
        {"fallback": "deterministic_backend_spec", "reason": str(reason)[:500]},
        ensure_ascii=False,
    )
    spec_doc = _persist_spec(
        prompt_payload,
        clean_dataset_doc,
        import_doc,
        raw_text=raw_text,
        response_json={},
        model="deterministic-backend",
        provider="Backend",
    )
    return spec_doc, {}
