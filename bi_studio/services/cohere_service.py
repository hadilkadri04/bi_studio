import json
import os

import frappe
import requests
from frappe import _
from frappe.utils import now_datetime

from bi_studio.config import COHERE_API_KEY_ENV, COHERE_SITE_CONFIG_KEY
from bi_studio.services.permissions import ensure_dashboard_access
from bi_studio.services.query import get_chart_data, get_kpi_value
from bi_studio.services.serialization import from_json, to_json


def build_dashboard_summary(dashboard):
    dataset = frappe.get_doc("BI Dataset", dashboard.dataset)
    widgets = from_json(dashboard.widgets_json, [])
    kpis = []
    charts = []

    for widget in widgets:
        if not widget.get("visible", True):
            continue
        if widget.get("widget_type") == "KPI":
            kpis.append(
                {
                    "title": widget.get("title"),
                    "calculation": widget.get("calculation_type"),
                    "value_field": widget.get("value_field"),
                    "value": get_kpi_value(dataset, widget),
                }
            )
        elif widget.get("widget_type") in {"Chart", "Table"}:
            charts.append(
                {
                    "title": widget.get("title"),
                    "chart_type": widget.get("chart_type"),
                    "category_field": widget.get("category_field"),
                    "value_field": widget.get("value_field"),
                    "calculation": widget.get("calculation_type"),
                    "data": get_chart_data(dataset, widget),
                }
            )

    return {
        "dashboard": dashboard.dashboard_name,
        "dashboard_type": dashboard.dashboard_type,
        "dataset": dataset.dataset_name,
        "row_count": dataset.row_count,
        "filters": from_json(dashboard.filters_json, {}),
        "kpis": kpis,
        "charts": charts,
    }


def analyze_dashboard_with_cohere(dashboard_name):
    dashboard = ensure_dashboard_access(dashboard_name)
    summary = build_dashboard_summary(dashboard)
    api_key = get_cohere_api_key()
    if not api_key:
        frappe.throw(_(f"La clé {COHERE_API_KEY_ENV} n'est pas configurée côté serveur."))

    prompt = build_prompt(summary)
    response_text = call_cohere(api_key, prompt)
    structured = parse_response(response_text)

    analysis = frappe.get_doc(
        {
            "doctype": "BI AI Analysis",
            "analysis_name": structured.get("title") or f"Analyse IA - {dashboard.dashboard_name}",
            "dashboard": dashboard.name,
            "dataset": dashboard.dataset,
            "generated_by": frappe.session.user,
            "summary_short": structured.get("summary_short"),
            "summary_detailed": structured.get("summary_detailed") or response_text,
            "kpi_interpretation": structured.get("kpi_interpretation"),
            "chart_interpretation": structured.get("chart_interpretation"),
            "trends": structured.get("trends"),
            "anomalies": structured.get("anomalies"),
            "recommendations": structured.get("recommendations"),
            "suggested_kpis": structured.get("suggested_kpis"),
            "suggested_charts": structured.get("suggested_charts"),
            "conclusion": structured.get("conclusion"),
            "confidence_level": structured.get("confidence_level"),
            "response_json": to_json({"raw": response_text, "structured": structured, "input": summary}),
            "generated_at": now_datetime(),
        }
    )
    analysis.insert(ignore_permissions=True)
    return analysis


def get_cohere_api_key():
    """Read the Cohere key from server-only configuration."""
    return (
        os.environ.get(COHERE_API_KEY_ENV)
        or frappe.conf.get(COHERE_SITE_CONFIG_KEY)
        or frappe.conf.get(COHERE_API_KEY_ENV)
    )


def call_cohere(api_key, prompt):
    response = requests.post(
        "https://api.cohere.com/v2/chat",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "command-a-03-2025",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        },
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    content = payload.get("message", {}).get("content", [])
    if content and isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return payload.get("text") or json.dumps(payload, ensure_ascii=False)


def build_prompt(summary):
    return f"""
Tu es un analyste BI. Analyse uniquement ce dashboard, sans demander de données externes.
Réponds en JSON valide avec les clés:
title, summary_short, summary_detailed, kpi_interpretation, chart_interpretation,
trends, anomalies, recommendations, suggested_kpis, suggested_charts, conclusion,
confidence_level.

Dashboard:
{json.dumps(summary, ensure_ascii=False, indent=2, default=str)}
""".strip()


def parse_response(response_text):
    text = response_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.replace("json\n", "", 1)
    return from_json(text, {"title": "Analyse IA", "summary_detailed": response_text, "confidence_level": "Moyen"})
