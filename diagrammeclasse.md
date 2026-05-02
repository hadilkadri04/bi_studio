# Conception UML — BI Studio

---

## 1. Introduction

Le module **BI Studio** est une application d'intelligence décisionnelle (Business Intelligence) construite sur le framework Frappe. Elle permet à des utilisateurs d'importer des données tabulaires (fichiers Excel), de les transformer, de les visualiser sous forme de tableaux de bord interactifs, et d'en obtenir une analyse automatisée par intelligence artificielle.

L'architecture du module repose sur trois couches distinctes et bien séparées :

- **La couche Modèle** (DocTypes Frappe) : représente les entités persistées en base de données. Chaque classe hérite de `frappe.model.document.Document` et correspond à une table MariaDB gérée par l'ORM Frappe.
- **La couche Service** : regroupe la logique métier pure, indépendante du protocole HTTP. Elle orchestre les opérations d'extraction-transformation-chargement (ETL), la gestion de l'entrepôt de données, le moteur de suggestion automatique, l'intégration à l'API Cohere, les contrôles de permissions et les suppressions en cascade.
- **La couche API** : expose des fonctions Python décorées `@frappe.whitelist()` qui constituent les points d'entrée REST consommés par le frontend Vue.js.

### Rôle de chaque entité principale

| Classe | Rôle |
|---|---|
| **BIDataset** | Entité centrale représentant un jeu de données importé. Elle agrège les métadonnées (nombre de lignes, colonnes, statut), les références aux tables analytiques SQL et les colonnes enfants. |
| **BIDatasetColumn** | Table enfant de `BIDataset`. Stocke le profil de chaque colonne (type, cardinalité, taux de nullité, valeurs d'exemple). |
| **BIChartDefinition** | Définit la configuration d'un graphique associé à un dataset (type, champs, agrégation, top-N). |
| **BIKPIDefinition** | Définit un indicateur-clé de performance calculé depuis une colonne du dataset (agrégation et format d'affichage). |
| **BIDashboard** | Représente un tableau de bord composé de widgets, de filtres et d'une disposition grille. Il référence un `BIDataset` source. |
| **BIDashboardWidget** | Table enfant de `BIDashboard`. Décrit chaque widget individuel : type (KPI, Chart, Table, Text), champs associés et visibilité. |
| **BIAIAnalysis** | Résultat d'une analyse automatisée d'un tableau de bord par l'API Cohere. Contient résumés, tendances, anomalies et recommandations. |
| **BIFavorite** | Marque-page utilisateur sur un `BIDataset`, `BIDashboard` ou `BIAIAnalysis`, via un lien dynamique. |
| **BIImportJob** | Traçabilité d'une opération d'import : fichier source, statut (Queued/Running/Success/Failed), horodatages, statistiques. |
| **BIWarehouseModel** | Représentation du schéma en étoile généré pour un dataset (tables brute, nettoyée, de faits, de dimensions). |
| **BIFactTable** | Métadonnées de la table de faits SQL générée (colonnes numériques, dates, catégories). |
| **BIDimensionTable** | Métadonnées d'une table de dimension SQL (type Category ou Date, colonne source). |
| **ColumnProfile** | Dataclass Python (non persistée) produite lors de l'ETL. Porte le profil statistique d'une colonne avant création des DocTypes. |
| **ETLService** | Orchestre la lecture du fichier Excel, le nettoyage, la détection de types et la création du job d'import. |
| **WarehouseService** | Crée et gère les tables analytiques SQL (raw, clean, fait, dimensions) dans MariaDB. |
| **QueryService** | Génère et exécute les requêtes SQL d'agrégation pour alimenter les KPIs et graphiques. |
| **SuggestionEngine** | Génère automatiquement des `BIChartDefinition`, `BIKPIDefinition` et un `BIDashboard` suggéré à partir des profils de colonnes. |
| **CohereService** | Sérialise un tableau de bord, construit un prompt et interroge l'API Cohere pour produire une `BIAIAnalysis`. |
| **PermissionService** | Implémente le contrôle d'accès par propriété : un utilisateur accède à ses propres objets ou à ceux dont il est propriétaire de l'objet parent. |
| **CleanupService** | Implémente les suppressions en cascade (dataset → dashboards → analyses → favoris → tables SQL). |
| **ExportService** | Exporte le jeu de données nettoyé en Excel et le tableau de bord sous forme d'image PNG. |
| **DashboardAPI** | Contrôleur REST pour la gestion des tableaux de bord (CRUD, rendu des widgets, export, suggestion). |
| **DatasetAPI** | Contrôleur REST pour l'import, la gestion et l'export des datasets. |
| **AIAnalysisAPI** | Contrôleur REST pour le déclenchement et la consultation des analyses IA. |
| **AdminAPI** | Contrôleur REST réservé aux administrateurs (statistiques globales, suppression forcée). |
| **FavoritesAPI** | Contrôleur REST pour la gestion des favoris utilisateur. |

---

## 3. Diagramme de classes

```plantuml
@startuml BI_Studio_Class_Diagram

skinparam classAttributeIconSize 0
skinparam classFontStyle Bold
skinparam classBackgroundColor #FAFAFA
skinparam classBorderColor #555555
skinparam packageBackgroundColor #EEF4FF
skinparam packageBorderColor #3366CC
skinparam ArrowColor #333333
skinparam linetype ortho

' ============================================================
' PACKAGE MODELS
' ============================================================
package "Modèles (DocTypes Frappe)" #EEF4FF {

  class BIDataset {
    + dataset_name : String <<unique>>
    + description : Text
    + tags : Data
    + status : Enum {Draft|Processing|Ready|Failed}
    + source_file : Attach
    + import_job : Link<BIImportJob>
    + row_count : Int
    + column_count : Int
    + raw_table : Data
    + clean_table : Data
    + fact_table : Data
    + columns : Table<BIDatasetColumn>
    --
    + validate()
    + on_trash()
  }

  class BIDatasetColumn {
    + column_label : Data
    + column_name : Data
    + data_type : Enum {Text|Number|Date}
    + display_order : Int
    + is_numeric : Boolean
    + is_category : Boolean
    + is_date : Boolean
    + distinct_count : Int
    + null_count : Int
    + sample_values_json : JSON
  }

  class BIChartDefinition {
    + dataset : Link<BIDataset>
    + title : Data
    + chart_type : Enum {Bar|Line|Pie|Donut|Histogram|Gauge|Combined|Table|KPI Card}
    + category_field : Data
    + value_field : Data
    + secondary_value_field : Data
    + calculation_type : Data
    + top_n : Int
    + display_order : Int
    + config_json : JSON
    + data_preview_json : JSON
  }

  class BIKPIDefinition {
    + dataset : Link<BIDataset>
    + label : Data
    + source_column : Data
    + calculation_type : Enum {Total|Moyenne|Minimum|Maximum|Nombre|Nombre unique}
    + format_type : Enum {Number|Currency|Percent}
    + display_order : Int
    + value_json : JSON
  }

  class BIDashboard {
    + dashboard_name : Data <<unique>>
    + description : Text
    + dataset : Link<BIDataset>
    + dashboard_type : Enum {System Suggested|User Created}
    + is_system_suggested : Boolean
    + generated_after_import : Boolean
    + widgets : Table<BIDashboardWidget>
    + widgets_json : Code
    + filters_json : Code
    + layout_json : Code
    --
    + validate()
    + on_trash()
  }

  class BIDashboardWidget {
    + widget_name : Data
    + widget_type : Enum {KPI|Chart|Table|Text}
    + chart_type : Data
    + value_field : Data
    + category_field : Data
    + calculation_type : Data
    + display_order : Int
    + visible : Boolean
    + filters_json : JSON
    + options_json : JSON
  }

  class BIAIAnalysis {
    + analysis_name : Data
    + dashboard : Link<BIDashboard>
    + dataset : Link<BIDataset>
    + generated_by : Link<User>
    + generated_at : Datetime
    + summary_short : Text
    + summary_detailed : LongText
    + kpi_interpretation : LongText
    + chart_interpretation : LongText
    + trends : LongText
    + anomalies : LongText
    + recommendations : LongText
    + conclusion : LongText
    + confidence_level : Data
    + response_json : JSON
    --
    + validate()
    + on_trash()
  }

  class BIFavorite {
    + user : Link<User>
    + reference_doctype : Enum {BI Dataset|BI Dashboard|BI AI Analysis}
    + reference_name : DynamicLink
    + label : Data
    + favorited_at : Datetime
    --
    + validate()
  }

  class BIImportJob {
    + dataset : Link<BIDataset>
    + source_file : Attach
    + imported_by : Link<User>
    + status : Enum {Queued|Running|Success|Failed}
    + started_at : Datetime
    + finished_at : Datetime
    + row_count : Int
    + column_count : Int
    + error_message : Text
  }

  class BIWarehouseModel {
    + dataset : Link<BIDataset>
    + raw_table : Data
    + clean_table : Data
    + fact_table : Data
    + model_json : JSON
    + relationships_json : JSON
    + generated_at : Datetime
  }

  class BIFactTable {
    + dataset : Link<BIDataset>
    + table_name : Data
    + row_count : Int
    + numeric_columns_json : JSON
    + date_columns_json : JSON
    + category_columns_json : JSON
  }

  class BIDimensionTable {
    + dataset : Link<BIDataset>
    + table_name : Data
    + dimension_type : Enum {Category|Date}
    + source_column : Data
    + row_count : Int
  }

}

' ============================================================
' PACKAGE SERVICES
' ============================================================
package "Services Métier" #FFF8EE {

  class ColumnProfile <<dataclass>> {
    + label : String
    + name : String
    + data_type : String
    + is_numeric : Boolean
    + is_category : Boolean
    + is_date : Boolean
    + distinct_count : Int
    + null_count : Int
    + sample_values : List
  }

  class ETLService <<service>> {
    + validate_extension(file_name)
    + resolve_file(file_url, file_name) : FileDoc
    + read_excel_file(path) : DataFrame
    + clean_dataframe(raw_df) : (DataFrame, List<ColumnProfile>)
    + build_dataset_columns(dataset_doc, profiles)
    + create_import_job(file_doc) : BIImportJob
    + preview_excel(file_url, file_name) : dict
  }

  class WarehouseService <<service>> {
    + create_analytical_tables(dataset_doc, raw_df, clean_df, profiles)
    + create_dimension_tables(dataset_doc, clean_df, profiles) : List
    + create_fact_table(fact_table, clean_df, profiles, dimensions)
    + sync_warehouse_docs(dataset_doc, model, profiles, row_count)
    + drop_dataset_tables(dataset_doc)
    + analytical_table_exists(name) : Boolean
    + ensure_clean_table_exists(dataset_doc)
  }

  class QueryService <<service>> {
    + get_dataset_columns(dataset_name) : List
    + validate_column(dataset_doc, column_name, allow_empty)
    + calculation_sql(calculation_type, value_field) : String
    + get_kpi_value(dataset_doc, widget) : Any
    + get_chart_data(dataset_doc, widget) : dict
    + get_histogram_data(dataset_doc, widget) : dict
    + get_clean_rows(dataset_doc, start, page_length, search, order_by, order_dir) : List
  }

  class SuggestionEngine <<service>> {
    + generate_definitions(dataset_doc, profiles)
    + create_chart_definition(dataset_doc, title, chart_type, ...) : BIChartDefinition
    + generate_suggested_dashboard(dataset) : BIDashboard
    + clear_generated_definitions(dataset_name)
    + dashboard_widget_row(widget) : dict
  }

  class CohereService <<service>> {
    + analyze_dashboard_with_cohere(dashboard_name) : dict
    + build_dashboard_summary(dashboard) : dict
    + build_prompt(summary) : String
    + call_cohere(api_key, prompt) : dict
    + parse_response(response_text) : dict
    + get_cohere_api_key() : String
  }

  class PermissionService <<service>> {
    + is_admin(user) : Boolean
    + ensure_authenticated()
    + ensure_admin()
    + get_dataset_permission_query(user) : String
    + get_dashboard_permission_query(user) : String
    + has_dataset_permission(doc, ptype, user) : Boolean
    + has_dashboard_permission(doc, ptype, user) : Boolean
    + has_ai_analysis_permission(doc, ptype, user) : Boolean
    + ensure_dataset_access(dataset_name, write) : BIDataset
    + ensure_dashboard_access(dashboard_name, write) : BIDashboard
    + ensure_ai_analysis_access(analysis_name, write) : BIAIAnalysis
  }

  class CleanupService <<service>> {
    + delete_dataset_cascade(dataset_name)
    + delete_dashboard_cascade(dashboard_name)
    + delete_ai_analysis_cascade(analysis_name)
    + delete_favorites(reference_doctype, reference_name)
    + delete_doc_if_exists(doctype, name)
  }

  class ExportService <<service>> {
    + export_clean_dataset_file(dataset_name) : FileURL
    + save_dashboard_png(dashboard_name, image_data) : String
  }

}

' ============================================================
' PACKAGE API CONTROLLERS
' ============================================================
package "Contrôleurs API (REST)" #EEFFEE {

  class DashboardAPI <<controller>> {
    + get_dashboards(search, dataset) : List
    + create_dashboard(dataset_name, ...) : BIDashboard
    + update_dashboard(dashboard_name, ...) : BIDashboard
    + rename_dashboard(dashboard_name, new_name) : String
    + get_dashboard_detail(dashboard_name) : dict
    + delete_dashboard(dashboard_name)
    + generate_suggested_dashboard(dataset_name) : BIDashboard
    + get_chart_data(dataset_name, widget_json) : dict
    + save_widget_config(dashboard_name, widgets_json)
    + export_dashboard_png(dashboard_name, image_data)
  }

  class DatasetAPI <<controller>> {
    + preview_dataset(file_url, file_name) : dict
    + import_dataset(file_url, file_name, ...) : BIDataset
    + get_datasets(search, status) : List
    + get_dataset_detail(dataset_name, ...) : dict
    + rename_dataset(dataset_name, ...) : BIDataset
    + delete_dataset(dataset_name)
    + export_clean_dataset(dataset_name) : FileURL
    + get_dataset_kpis(dataset_name) : List
    + get_dataset_charts(dataset_name) : List
    + get_suggested_dashboard(dataset_name) : BIDashboard
  }

  class AIAnalysisAPI <<controller>> {
    + analyze_dashboard(dashboard_name) : BIAIAnalysis
    + regenerate_ai_analysis(analysis_name, ...) : BIAIAnalysis
    + get_ai_analyses(search) : List
    + get_ai_analysis_detail(analysis_name) : dict
    + rename_ai_analysis(analysis_name, new_name)
    + delete_ai_analysis(analysis_name)
  }

  class AdminAPI <<controller>> {
    + get_admin_dashboard_summary() : dict
    + get_imports_over_time(group_by, date_from, date_to) : List
    + get_all_datasets() : List
    + get_all_dashboards() : List
    + get_all_ai_analyses() : List
    + get_recent_imports(limit) : List
    + admin_delete_dataset(dataset_name)
    + admin_delete_dashboard(dashboard_name)
    + admin_delete_ai_analysis(analysis_name)
  }

  class FavoritesAPI <<controller>> {
    + toggle_favorite(reference_doctype, reference_name) : dict
    + get_favorites() : List
  }

}

' ============================================================
' RELATIONS — MODELES
' ============================================================

' Composition (child tables)
BIDashboard "1" *-- "0..*" BIDashboardWidget : widgets >

BIDataset "1" *-- "0..*" BIDatasetColumn : columns >

' Associations DocTypes
BIDashboard "0..*" --> "1" BIDataset : référence dataset >

BIAIAnalysis "0..*" --> "1" BIDashboard : analyse >
BIAIAnalysis "0..*" --> "0..1" BIDataset : référence >

BIChartDefinition "0..*" --> "1" BIDataset : appartient à >
BIKPIDefinition "0..*" --> "1" BIDataset : appartient à >
BIImportJob "0..*" --> "1" BIDataset : trace >

BIWarehouseModel "0..*" --> "1" BIDataset : modélise >
BIFactTable "0..*" --> "1" BIDataset : factorise >
BIDimensionTable "0..*" --> "1" BIDataset : dimensionne >

BIWarehouseModel "1" ..> "0..*" BIFactTable : référence (JSON)
BIWarehouseModel "1" ..> "0..*" BIDimensionTable : référence (JSON)

' BIFavorite dynamic link
BIFavorite "0..*" ..> BIDataset : <<dynamic link>>
BIFavorite "0..*" ..> BIDashboard : <<dynamic link>>
BIFavorite "0..*" ..> BIAIAnalysis : <<dynamic link>>

' ============================================================
' RELATIONS — SERVICES → MODELES
' ============================================================

ETLService ..> ColumnProfile : produit >
ETLService ..> BIDataset : crée >
ETLService ..> BIDatasetColumn : crée >
ETLService ..> BIImportJob : crée >

WarehouseService ..> ColumnProfile : utilise
WarehouseService ..> BIWarehouseModel : crée >
WarehouseService ..> BIFactTable : crée >
WarehouseService ..> BIDimensionTable : crée >

QueryService ..> BIDataset : lit
QueryService ..> BIDatasetColumn : lit

SuggestionEngine ..> ColumnProfile : utilise
SuggestionEngine ..> BIChartDefinition : crée >
SuggestionEngine ..> BIKPIDefinition : crée >
SuggestionEngine ..> BIDashboard : crée >

CohereService ..> BIDashboard : lit
CohereService ..> BIAIAnalysis : crée >

CleanupService ..> BIDataset : supprime
CleanupService ..> BIDashboard : supprime
CleanupService ..> BIAIAnalysis : supprime
CleanupService ..> BIFavorite : supprime

ExportService ..> BIDataset : lit
ExportService ..> BIDashboard : lit

' ============================================================
' RELATIONS — API → SERVICES
' ============================================================

DashboardAPI ..> QueryService : utilise
DashboardAPI ..> SuggestionEngine : utilise
DashboardAPI ..> PermissionService : utilise
DashboardAPI ..> CleanupService : utilise
DashboardAPI ..> ExportService : utilise

DatasetAPI ..> ETLService : utilise
DatasetAPI ..> WarehouseService : utilise
DatasetAPI ..> SuggestionEngine : utilise
DatasetAPI ..> PermissionService : utilise
DatasetAPI ..> CleanupService : utilise
DatasetAPI ..> QueryService : utilise
DatasetAPI ..> ExportService : utilise

AIAnalysisAPI ..> CohereService : utilise
AIAnalysisAPI ..> PermissionService : utilise
AIAnalysisAPI ..> CleanupService : utilise

AdminAPI ..> PermissionService : utilise
AdminAPI ..> CleanupService : utilise

FavoritesAPI ..> PermissionService : utilise

@enduml
```

---

### Légende des relations

| Symbole | Signification |
|---|---|
| `*--` | Composition (table enfant, cycle de vie lié) |
| `-->` | Association (lien de référence persisté en base) |
| `..>` | Dépendance (utilisation temporaire, non persistée) |
| `<<dynamic link>>` | Lien polymorphe Frappe vers plusieurs DocTypes |
| `<<dataclass>>` | Classe de données Python non persistée |
| `<<service>>` | Module de logique métier stateless |
| `<<controller>>` | Point d'entrée REST (`@frappe.whitelist()`) |

---

### Vue synthétique du flux de données

```
Fichier Excel
    │
    ▼
DatasetAPI.import_dataset()
    │
    ├──▶ ETLService ──▶ ColumnProfile[]
    │         │
    │         ├──▶ BIDataset (status: Processing)
    │         ├──▶ BIDatasetColumn[]
    │         └──▶ BIImportJob
    │
    ├──▶ WarehouseService
    │         ├──▶ BIWarehouseModel
    │         ├──▶ BIFactTable
    │         └──▶ BIDimensionTable[]
    │
    ├──▶ SuggestionEngine
    │         ├──▶ BIKPIDefinition[]
    │         ├──▶ BIChartDefinition[]
    │         └──▶ BIDashboard (suggéré)
    │
    └──▶ BIDataset (status: Ready)

BIDashboard (rendu)
    │
    ├── BIDashboardWidget [KPI]  ──▶ QueryService.get_kpi_value()
    │                                    │
    │                                    └──▶ SELECT SUM/AVG/... FROM bi_clean_[token]
    │
    └── BIDashboardWidget [Chart] ──▶ QueryService.get_chart_data()
                                           │
                                           └──▶ SELECT cat, agg FROM bi_clean_[token] GROUP BY cat

BIDashboard (analyse IA)
    │
    └──▶ AIAnalysisAPI.analyze_dashboard()
              │
              └──▶ CohereService
                        ├──▶ build_dashboard_summary()
                        ├──▶ call_cohere() [POST api.cohere.com/v2/chat]
                        └──▶ BIAIAnalysis (persisté)
```
