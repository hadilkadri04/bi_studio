MAX_IMPORT_ROWS = 1000

ALLOWED_IMPORT_EXTENSIONS = [".xlsx", ".xls", ".csv"]

ALLOWED_DATASET_EXPORT_EXTENSIONS = [".xlsx"]

ALLOWED_DASHBOARD_EXPORT_EXTENSIONS = [".png"]

GOOGLE_API_KEY_ENV = "GOOGLE_API_KEY"

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"

GEMINI_SITE_CONFIG_KEY = "gemini_api_key"

GEMINI_MODEL = "gemini-2.5-flash"

DEFAULT_TOP_N = 10

SUPPORTED_CALCULATIONS = {
    "Total": "SUM",
    "Moyenne": "AVG",
    "Minimum": "MIN",
    "Maximum": "MAX",
    "Nombre": "COUNT",
    "Nombre unique": "COUNT DISTINCT",
}

SUPPORTED_CHART_TYPES = [
    "Bar",
    "Line",
    "Pie",
    "Donut",
    "Histogram",
    "Gauge",
    "Combined",
    "Table",
    "KPI Card",
]
