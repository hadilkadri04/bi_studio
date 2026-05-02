# BI Studio / Data Studio - Conception Production

## 1. Architecture globale

BI Studio est une custom app Frappe / ERPNext intégrée au Desk via la page standard `bi_studio`.

Route principale:

- `/desk/bi_studio`

Route alternative:

- `/bi-studio`, page web simple redirigeant l'utilisateur vers le Desk.

Architecture:

- DocTypes Frappe: métadonnées, permissions, favoris, dashboards, analyses IA.
- Tables SQL dédiées: données brutes, données nettoyées, données principales, catégories de regroupement.
- Services backend: ETL Excel, mini warehouse, moteur de suggestion, requêtes agrégées, exports, IA Cohere.
- Frontend Desk: une page SPA Frappe avec sidebar, routeur interne, Chart.js, import wizard, builder et admin dashboard.

Le dataset est figé après import. Le bouton `Refresh` recharge uniquement l'affichage, les KPI, les graphiques et les données depuis les tables nettoyées.

## 2. Arborescence

```text
apps/bi_studio/
  README.md
  pyproject.toml
  MANIFEST.in
  conception.md
  bi_studio/
    __init__.py
    hooks.py
    install.py
    config.py
    modules.txt
    api/
      dataset.py
      dashboard.py
      ai.py
      favorites.py
      admin.py
    services/
      etl.py
      warehouse.py
      suggestion_engine.py
      query.py
      export.py
      cohere_service.py
      permissions.py
      naming.py
      serialization.py
    bi_studio/
      page/bi_studio/
        bi_studio.json
        bi_studio.py
        bi_studio.js
        bi_studio.css
      doctype/
        bi_dataset/
        bi_dataset_column/
        bi_import_job/
        bi_warehouse_model/
        bi_fact_table/
        bi_dimension_table/
        bi_kpi_definition/
        bi_chart_definition/
        bi_dashboard/
        bi_dashboard_widget/
        bi_ai_analysis/
        bi_favorite/
    desktop_icon/bi_studio.json
    workspace_sidebar/bi_studio.json
    templates/pages/bi-studio.html
```

## 3. Configuration globale

Fichier: `bi_studio/config.py`

```python
MAX_IMPORT_ROWS = 1000
ALLOWED_IMPORT_EXTENSIONS = [".xlsx", ".xls"]
ALLOWED_DATASET_EXPORT_EXTENSIONS = [".xlsx"]
ALLOWED_DASHBOARD_EXPORT_EXTENSIONS = [".png"]
COHERE_API_KEY_ENV = "COHERE_API_KEY"
```

La clé Cohere est lue uniquement depuis l'environnement backend.

## 4. Intégration Desk / Workspace

Fichiers:

- `bi_studio/desktop_icon/bi_studio.json`
- `bi_studio/workspace_sidebar/bi_studio.json`
- `bi_studio/install.py`

Icône:

- label: `BI Studio`
- icon: `bar-chart-3`
- route: `/desk/bi_studio`
- visible pour les utilisateurs ayant accès au Desk.

Le rôle `User du wizio` est créé à l'installation s'il n'existe pas.

## 5. Sidebar

Structure frontend dans `page/bi_studio/bi_studio.js`:

- En-tête: logo BI Studio, titre `BI Studio`, sous-titre `Wizio ERP`, bouton de réduction.
- Actions rapides: Recherche `Ctrl + K`, BI Studio.
- Mes données: Datasets, Tableaux de bord, AI Analyses, Favorites.
- Administration: Admin Dashboard, All Datasets, All Dashboards, All AI Analyses, Import Jobs.
- Footer: initiales, nom, email.

La section Administration est visible uniquement pour `Administrator` et `System Manager`.

## 6. Routes

Routes utilisateur:

- `/desk/bi_studio`
- `/desk/bi_studio/datasets`
- `/desk/bi_studio/dashboards`
- `/desk/bi_studio/ai-analyses`
- `/desk/bi_studio/favorites`

Routes administration:

- `/desk/bi_studio/admin`
- `/desk/bi_studio/admin/datasets`
- `/desk/bi_studio/admin/dashboards`
- `/desk/bi_studio/admin/ai-analyses`
- `/desk/bi_studio/admin/import-jobs`

Routes internes:

- `/desk/bi_studio/dataset/:dataset_name`
- `/desk/bi_studio/dashboard/:dashboard_name`
- `/desk/bi_studio/dashboard-builder/new`
- `/desk/bi_studio/dashboard-builder/new/:dataset_name`
- `/desk/bi_studio/dashboard-builder/:dashboard_name`
- `/desk/bi_studio/ai-analysis/:analysis_name`

Chaque route est rendue par le routeur de la page Desk `bi_studio`.

## 7. DocTypes

### BI Dataset

Rôle: métadonnées du dataset figé.

Champs essentiels:

- `dataset_name`
- `description`
- `tags`
- `status`
- `source_file`
- `row_count`
- `column_count`
- `imported_at`
- `import_job`
- `suggested_dashboard`
- `raw_table`
- `clean_table`
- `fact_table`
- `warehouse_model_json`
- table enfant `columns`

Actions autorisées:

- renommer le nom affiché
- modifier description et tags
- exporter le dataset nettoyé
- supprimer le dataset et ses dépendances

Actions interdites:

- modifier les lignes
- modifier les colonnes
- relancer l'ETL
- modifier les règles ETL

### BI Dataset Column

Table enfant de `BI Dataset`.

Champs:

- `column_label`
- `column_name`
- `data_type`
- `is_numeric`
- `is_category`
- `is_date`
- `distinct_count`
- `null_count`
- `sample_values_json`

### BI Import Job

Suivi global de l'import.

Champs:

- `dataset`
- `source_file`
- `imported_by`
- `status`
- `started_at`
- `finished_at`
- `row_count`
- `column_count`
- `error_message`

### BI Warehouse Model

Métadonnées internes non exposées à l'utilisateur.

Champs:

- `dataset`
- `raw_table`
- `clean_table`
- `fact_table`
- `model_json`
- `relationships_json`

### BI Fact Table

Référence de la table de données principales.

Champs:

- `dataset`
- `table_name`
- `row_count`
- `numeric_columns_json`
- `date_columns_json`
- `category_columns_json`

### BI Dimension Table

Référence des tables de catégories de regroupement.

Champs:

- `dataset`
- `table_name`
- `dimension_type`
- `source_column`
- `row_count`

### BI KPI Definition

Définitions de KPI générées automatiquement.

Champs:

- `dataset`
- `label`
- `source_column`
- `calculation_type`
- `format_type`
- `display_order`
- `value_json`

### BI Chart Definition

Définitions de graphiques générées automatiquement.

Champs:

- `dataset`
- `title`
- `chart_type`
- `category_field`
- `value_field`
- `secondary_value_field`
- `calculation_type`
- `top_n`
- `config_json`
- `data_preview_json`

### BI Dashboard

Dashboard suggéré ou utilisateur.

Champs:

- `dashboard_name`
- `description`
- `dataset`
- `dashboard_type`
- `is_system_suggested`
- `is_user_created`
- `generated_after_import`
- `source_import_job`
- `widgets_json`
- `filters_json`
- `layout_json`
- table enfant `widgets`
- `created_at`

Valeurs:

- `System Suggested`
- `User Created`

### BI Dashboard Widget

Table enfant de `BI Dashboard`.

Champs:

- `widget_name`
- `widget_type`
- `chart_type`
- `value_field`
- `category_field`
- `calculation_type`
- `display_order`
- `visible`
- `filters_json`
- `options_json`

### BI AI Analysis

Analyse IA liée obligatoirement à un dashboard.

Champs:

- `analysis_name`
- `dashboard`
- `dataset`
- `generated_by`
- `generated_at`
- `summary_short`
- `summary_detailed`
- `kpi_interpretation`
- `chart_interpretation`
- `trends`
- `anomalies`
- `recommendations`
- `suggested_kpis`
- `suggested_charts`
- `conclusion`
- `confidence_level`
- `response_json`

Seul `analysis_name` est modifiable par l'utilisateur.

### BI Favorite

Favoris propres à chaque utilisateur.

Champs:

- `user`
- `reference_doctype`
- `reference_name`
- `label`
- `favorited_at`

Types supportés:

- `BI Dataset`
- `BI Dashboard`
- `BI AI Analysis`

## 8. Mini Data Warehouse interne

Pour chaque dataset, le backend crée:

- table brute: `bi_raw_*`
- table nettoyée: `bi_clean_*`
- table de données principales: `bi_fact_*`
- tables de catégories ou périodes: `bi_dim_*`
- modèle analytique JSON: `BI Warehouse Model.model_json`

Les noms techniques ne sont jamais affichés dans l'interface.

## 9. Création des tables SQL analytiques

Fichier: `services/warehouse.py`

Stratégie:

1. Générer des noms SQL stables avec hash du dataset.
2. Créer la table brute avec colonnes `LONGTEXT`.
3. Créer la table nettoyée avec types simples `DOUBLE`, `DATE`, `LONGTEXT`.
4. Créer une table de regroupement pour chaque catégorie ou période détectée.
5. Créer une table de données principales avec valeurs numériques et clés de regroupement.
6. Enregistrer les références dans les DocTypes internes.

Toutes les colonnes et tables sont validées par identifiants SQL stricts.

## 10. Flux ETL

Fichier: `services/etl.py`

Flux:

1. Résoudre le fichier Frappe `File`.
2. Valider extension `.xlsx` ou `.xls`.
3. Lire Excel avec pandas.
4. Refuser plus de 1000 lignes avec le message demandé.
5. Standardiser les noms de colonnes.
6. Nettoyer les espaces.
7. Remplacer les valeurs vides simples par `None`.
8. Supprimer les doublons.
9. Détecter les types.
10. Convertir nombres et dates.
11. Profiler distincts, nulls, exemples.
12. Créer les tables SQL analytiques.
13. Générer KPI, graphiques et dashboard suggéré.

L'ETL ne s'exécute qu'une fois, à l'import.

## 11. Dashboard Suggestion Engine

Fichier: `services/suggestion_engine.py`

Le moteur est déterministe et n'utilise pas Cohere.

Règles:

- date + valeur numérique: graphique `Line`, calcul `Total`
- catégorie + valeur numérique: graphique `Bar`, calcul `Total`, Top 10
- catégorie avec peu de valeurs: `Donut`
- valeur numérique seule: `Histogram`
- deux valeurs numériques avec catégorie ou période: `Combined`
- maximum 5 KPI cards

Le dashboard généré est enregistré dans `BI Dashboard` avec:

- `dashboard_type = System Suggested`
- `is_system_suggested = 1`
- `generated_after_import = 1`

Nom:

```text
Dashboard suggéré - Nom du Dataset
```

## 12. Types de dashboards

Admin Dashboard:

- réservé à `Administrator` et `System Manager`
- statistiques globales
- maximum 5 KPI cards

Dashboard suggéré:

- généré automatiquement après import
- modifiable sans modifier le dataset

Dashboard utilisateur:

- créé via le Dashboard Builder
- widgets, filtres et layout modifiables

## 13. Dashboard Builder

Libellés UI:

- Nom du graphique
- Type de graphique
- Valeur à analyser
- Catégorie ou période
- Type de calcul
- Filtre
- Top N
- Format d'affichage

Termes interdits en UI:

- mesure
- dimension
- table de faits
- table de dimensions
- champ SQL
- jointure
- modèle warehouse

Types:

- KPI
- Chart
- Table
- Text

Graphiques:

- Bar
- Line
- Pie
- Donut
- Histogram
- Gauge
- Combined
- Table
- KPI Card

## 14. Exports

Dataset:

- API: `bi_studio.api.dataset.export_clean_dataset`
- format: `.xlsx`
- source: table nettoyée
- stockage: `File` privé attaché au `BI Dataset`

Dashboard:

- API: `bi_studio.api.dashboard.export_dashboard_png`
- format: `.png`
- capture frontend via `html2canvas` ou canvas Chart.js
- stockage: `File` privé attaché au `BI Dashboard`

Graphique:

- export local PNG via canvas Chart.js.

## 15. APIs backend

Dataset:

- `preview_dataset`
- `import_dataset`
- `get_datasets`
- `get_dataset_detail`
- `rename_dataset`
- `export_clean_dataset`
- `delete_dataset`
- `get_dataset_kpis`
- `get_dataset_charts`
- `get_suggested_dashboard`

Dashboard:

- `create_dashboard`
- `update_dashboard`
- `rename_dashboard`
- `get_dashboards`
- `get_dashboard_detail`
- `delete_dashboard`
- `export_dashboard_png`
- `generate_suggested_dashboard`
- `get_chart_data`
- `save_widget_config`

AI Analysis:

- `analyze_dashboard`
- `regenerate_ai_analysis`
- `get_ai_analyses`
- `get_ai_analysis_detail`
- `rename_ai_analysis`
- `delete_ai_analysis`

Favorites:

- `toggle_favorite`
- `get_favorites`

Admin:

- `get_admin_dashboard_summary`
- `get_imports_over_time`
- `get_all_datasets`
- `get_all_dashboards`
- `get_all_ai_analyses`
- `get_recent_imports`
- `admin_delete_dataset`
- `admin_delete_dashboard`
- `admin_delete_ai_analysis`

## 16. Cohere backend

Fichier: `services/cohere_service.py`

L'IA analyse uniquement les dashboards.

Le backend:

1. charge le dashboard
2. charge le dataset source
3. calcule les KPI affichés
4. calcule les données agrégées des graphiques affichés
5. ajoute les filtres actifs
6. construit un résumé JSON
7. appelle Cohere via `COHERE_API_KEY`
8. sauvegarde dans `BI AI Analysis`

La clé n'est jamais exposée au frontend.

## 17. Admin Dashboard

API:

```text
GET /api/method/bi_studio.api.admin.get_admin_dashboard_summary
```

Réponse:

- `total_datasets`
- `total_dashboards`
- `total_ai_analyses`
- `top_ai_user`
- `imports_over_time_summary`
- `dataset_usage_rate`

Graphiques:

- Importations en fonction du temps: Line chart
- Taux d'exploitation des datasets: Donut chart

## 18. Composants frontend

Fichier: `page/bi_studio/bi_studio.js`

Composants:

- `BIStudioApp`
- sidebar
- page header
- import wizard
- data table cards
- KPI cards
- chart cards
- AI card
- dashboard builder
- admin summary
- favorites table

CSS:

- `page/bi_studio/bi_studio.css`

Chart rendering:

- Chart.js chargé dynamiquement
- fallback tableau si Chart.js indisponible

## 19. Design des tableaux

Les tableaux dataset sont rendus dans des cards:

- fond blanc
- bordure supérieure bleue
- coins 8px
- ombre légère
- header clair
- métadonnées sous titre
- lignes alternées
- hover effect
- nombres alignés à droite
- texte aligné à gauche
- recherche locale
- responsive

## 20. Sécurité et permissions

Fichier: `services/permissions.py`

Règles:

- utilisateur connecté obligatoire
- utilisateur standard voit ses propres datasets
- utilisateur standard voit ses propres dashboards
- utilisateur standard voit ses propres analyses IA
- admin voit tout
- dashboards suivent les droits du dataset
- analyses IA suivent les droits du dashboard
- favoris propres à l'utilisateur
- endpoints admin protégés par `ensure_admin`
- clé Cohere côté serveur uniquement

## 21. Performance

Stratégie:

- limite stricte 1000 lignes
- ETL synchrone rapide
- tables SQL dédiées
- profils colonnes pré-calculés
- KPI et graphiques calculés depuis tables nettoyées
- export dataset par flux mémoire `BytesIO`
- pas de versionnement ni logs détaillés

## 22. Tests recommandés

Tests unitaires:

- validation extension Excel
- limite 1000 lignes
- standardisation noms colonnes
- détection numérique/date/catégorie
- génération noms SQL
- permissions utilisateur/admin

Tests d'intégration:

- import `.xlsx`
- import `.xls`
- refus fichier non Excel
- refus fichier >1000 lignes
- création dashboard suggéré
- export `.xlsx`
- analyse IA avec clé mockée
- suppression dataset et cascade

Tests frontend:

- routes principales
- routes admin protégées
- import wizard
- dashboard viewer
- dashboard builder
- favoris
- export PNG

## 23. Matrice des cas d'utilisation

| Cas | Acteur | Résultat |
| --- | --- | --- |
| Importer fichier Excel valide | Utilisateur | Dataset prêt + dashboard suggéré |
| Importer fichier non Excel | Utilisateur | Erreur format |
| Importer fichier >1000 lignes | Utilisateur | Erreur limite |
| Prévisualiser avant import | Utilisateur | Aperçu 20 lignes |
| Consulter dataset | Propriétaire | Données nettoyées paginées |
| Renommer dataset | Propriétaire | Nom affiché mis à jour |
| Exporter dataset | Propriétaire | Fichier `.xlsx` privé |
| Créer dashboard | Propriétaire dataset | Dashboard utilisateur |
| Modifier dashboard suggéré | Propriétaire | Dashboard modifié, dataset inchangé |
| Exporter dashboard | Propriétaire | Fichier `.png` privé |
| Générer analyse IA | Propriétaire dashboard | `BI AI Analysis` créé |
| Régénérer analyse IA | Propriétaire | Nouvelle analyse IA |
| Ajouter favori | Utilisateur | Favori utilisateur |
| Supprimer dataset | Propriétaire/admin | Cascade dashboards, analyses, favoris, tables SQL |
| Consulter admin dashboard | Administrator/System Manager | KPI globaux |
| Accéder admin sans droit | Utilisateur | Accès refusé |

## 24. Commentaires professionnels dans le code

Le code privilégie des fonctions nommées et des responsabilités courtes:

- `etl.py`: import et nettoyage
- `warehouse.py`: matérialisation SQL
- `suggestion_engine.py`: règles BI déterministes
- `query.py`: agrégations sécurisées
- `cohere_service.py`: IA côté serveur
- `permissions.py`: contrôle d'accès centralisé

