# Conception de BI Studio
## Documentation technique et fonctionnelle

---

## 1. Introduction

Dans un contexte où les organisations cherchent à valoriser leurs données pour appuyer la prise de décision, la Business Intelligence (BI) occupe une place centrale dans les systèmes d'information modernes. BI Studio est une solution de Business Intelligence développée comme application personnalisée (custom app) pour la plateforme Frappe/ERPNext. Elle permet aux utilisateurs de transformer des jeux de données bruts importés depuis des fichiers Excel en tableaux de bord interactifs, exploitables et personnalisables, sans nécessiter de compétences techniques avancées.

BI Studio repose sur une architecture modulaire qui assure la séparation des responsabilités entre la couche d'extraction, de transformation et de chargement des données (ETL), la couche de persistance analytique (entrepôt de données), la couche d'exposition (API REST), et la couche de présentation (interface utilisateur monopage). L'intégration d'un moteur d'intelligence artificielle externe (Cohere) permet de générer automatiquement des interprétations textuelles des tableaux de bord, enrichissant l'expérience analytique des utilisateurs.

Ce document présente la conception complète de BI Studio, en s'appuyant exclusivement sur l'analyse du code source disponible. Il couvre l'architecture fonctionnelle, les modèles de données, les cas d'utilisation, les diagrammes UML et les indicateurs exploités par la plateforme.

---

## 2. Présentation générale du système

### 2.1 Vue d'ensemble

BI Studio est structuré autour de plusieurs blocs fonctionnels complémentaires :

| Bloc fonctionnel | Description |
|---|---|
| Authentification et gestion des accès | Contrôle des droits d'accès par rôle (administrateur, utilisateur standard) |
| Importation des jeux de données | Chargement de fichiers Excel (.xlsx, .xls) avec validation, nettoyage et transformation |
| Gestion des datasets | Consultation, édition des métadonnées, visualisation paginée, exportation |
| Génération automatique de tableaux de bord | Création d'un dashboard suggéré après chaque importation réussie |
| Création de tableaux de bord personnalisés | Construction manuelle d'un dashboard via un éditeur visuel (builder) |
| Gestion des widgets | Ajout, suppression, déplacement, redimensionnement et configuration des widgets |
| Gestion des KPI | Calcul et affichage des indicateurs clés de performance |
| Gestion des graphiques et tableaux | Visualisations de type Bar, Line, Pie, Donut, Histogram, Gauge, Combined, Table |
| Filtres et interactions | Filtres globaux et filtres spécifiques aux widgets |
| Analyse par intelligence artificielle | Génération d'interprétations automatiques via l'API Cohere |
| Tableau de bord administrateur | Suivi global de la plateforme : datasets, dashboards, analyses IA, importations |
| Exportation et partage | Export des datasets en .xlsx et des dashboards en .png |
| Favoris et personnalisation | Marquage de datasets, dashboards ou analyses comme favoris |
| Actualisation des données | Rafraîchissement des KPI, graphiques et tableaux de bord |

### 2.2 Architecture technique

**Pile technologique :**
- **Backend :** Python 3.10+, framework Frappe 15.0+, ERPNext 15.0+
- **Frontend :** JavaScript (SPA), jQuery, Chart.js
- **Base de données :** MySQL/InnoDB
- **Traitement des données :** Pandas, OpenPyXL
- **Intelligence artificielle externe :** API Cohere (modèle `command-a-03-2025`)

**Localisation du projet :** `/home/dell/frappe-bench/apps/bi_studio/`

**Version :** 0.1.0

### 2.3 Organisation des répertoires

```
apps/bi_studio/
├── bi_studio/
│   ├── hooks.py                    # Hooks Frappe et permissions
│   ├── config.py                   # Configuration globale de l'application
│   ├── install.py                  # Procédure d'installation
│   ├── api/                        # Endpoints REST (5 modules)
│   │   ├── dataset.py
│   │   ├── dashboard.py
│   │   ├── ai.py
│   │   ├── favorites.py
│   │   └── admin.py
│   ├── services/                   # Logique métier (9 modules)
│   │   ├── etl.py
│   │   ├── warehouse.py
│   │   ├── suggestion_engine.py
│   │   ├── query.py
│   │   ├── cohere_service.py
│   │   ├── export.py
│   │   ├── permissions.py
│   │   ├── serialization.py
│   │   └── naming.py
│   └── bi_studio/
│       ├── page/bi_studio/         # Application SPA principale
│       │   ├── bi_studio.js        # Frontend (~2000 lignes)
│       │   ├── bi_studio.py        # Contrôleur de page
│       │   └── bi_studio.css
│       └── doctype/                # 12 DocTypes Frappe
```

---

## 3. Identification des fonctionnalités principales

### 3.1 Authentification et gestion des accès

**Objectif :** Contrôler l'accès à la plateforme et restreindre les opérations selon le rôle de l'utilisateur.

**Acteurs :** Utilisateur standard, Administrateur, Système Frappe

**Fichiers et classes impliqués :**
- `services/permissions.py` — module central de contrôle d'accès
- `hooks.py` — déclaration des hooks `permission_query_conditions` et `has_permission`
- `install.py` — création du rôle personnalisé "User du wizio"

**Modèle de permissions :**

| Rôle | Périmètre |
|---|---|
| Administrator | Accès complet à toutes les données de tous les utilisateurs |
| System Manager | Accès complet à toutes les données de tous les utilisateurs |
| User du wizio | Accès limité aux propres données de l'utilisateur |

**Fonctions principales :**

| Fonction | Description |
|---|---|
| `is_admin(user)` | Vérifie si l'utilisateur possède le rôle Administrator ou System Manager |
| `ensure_authenticated()` | Lève une exception si la session est de type "Guest" |
| `ensure_admin()` | Lève une exception si l'utilisateur n'est pas administrateur |
| `get_dataset_permission_query(user)` | Clause SQL WHERE pour filtrer les datasets par propriétaire |
| `get_dashboard_permission_query(user)` | Clause SQL WHERE pour filtrer les dashboards par propriétaire |
| `get_ai_analysis_permission_query(user)` | Clause SQL WHERE pour filtrer les analyses IA |
| `get_favorite_permission_query(user)` | Clause SQL WHERE pour filtrer les favoris de l'utilisateur |
| `has_dataset_permission(doc, ptype, user)` | Vérification au niveau du document |
| `ensure_dataset_access(dataset_name, write)` | Garde d'accès pour les endpoints dataset |
| `ensure_dashboard_access(dashboard_name, write)` | Garde d'accès pour les endpoints dashboard |

**Mécanisme :** Les hooks `permission_query_conditions` de Frappe sont déclarés dans `hooks.py` pour chaque DocType concerné (BI Dataset, BI Dashboard, BI AI Analysis, BI Favorite, BI Import Job). Chaque requête API commence par `ensure_authenticated()` ; les endpoints administrateur appellent de plus `ensure_admin()`.

---

### 3.2 Importation des jeux de données

**Objectif :** Permettre à l'utilisateur de charger un fichier Excel dans la plateforme, de le valider, de le nettoyer et d'alimenter l'entrepôt de données analytique.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers et classes impliqués :**
- `api/dataset.py` — fonctions `preview_dataset()` et `import_dataset()`
- `services/etl.py` — pipeline ETL complet
- `services/warehouse.py` — création des tables SQL analytiques
- `services/suggestion_engine.py` — génération du dashboard suggéré
- DocTypes : `BI Import Job`, `BI Dataset`, `BI Dataset Column`

**Dataclass `ColumnProfile` (`etl.py`) :**

```python
@dataclass
class ColumnProfile:
    label: str          # Nom original de la colonne
    name: str           # Nom SQL nettoyé
    data_type: str      # Text | Number | Date
    is_numeric: bool
    is_category: bool
    is_date: bool
    distinct_count: int
    null_count: int
    sample_values: list # 5 valeurs d'exemple
```

**Étapes du pipeline ETL (`etl.py`) :**

1. `validate_extension(file_name)` — vérifie l'extension (.xlsx, .xls)
2. `resolve_file(file_url, file_name)` — localise le document `Frappe File`
3. `read_excel_file(path)` — charge le fichier avec Pandas ; limite à 1 000 lignes
4. `clean_dataframe(raw_df)` — nettoyage complet :
   - Déduplication des noms de colonnes
   - Suppression des espaces en début et fin de chaîne
   - Remplacement des variantes nulles (`NaN`, `None`, chaînes vides) par `None`
   - Suppression des doublons de lignes
   - Détection automatique des types :
     - Numérique : ≥ 70 % de valeurs convertibles en float
     - Date : ≥ 60 % de valeurs convertibles en datetime
     - Texte : cas par défaut
5. `build_dataset_columns(dataset_doc, profiles)` — peuple la table enfant `BI Dataset Column`
6. `create_import_job(file_doc)` — crée l'enregistrement d'audit `BI Import Job`

**Contraintes :**
- Format autorisé : `.xlsx`, `.xls` uniquement (configurable dans `config.py` : `ALLOWED_IMPORT_EXTENSIONS`)
- Limite de lignes : 1 000 (configurable : `MAX_IMPORT_ROWS = 1000`)

---

### 3.3 Gestion des datasets

**Objectif :** Permettre la consultation, l'édition des métadonnées, la visualisation paginée et la suppression des jeux de données importés.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `api/dataset.py`
- `services/query.py`
- `services/export.py`
- DocTypes : `BI Dataset`, `BI Dataset Column`, `BI Warehouse Model`, `BI Fact Table`, `BI Dimension Table`

**Endpoints principaux (`api/dataset.py`) :**

| Fonction | Action |
|---|---|
| `get_datasets(search, status)` | Liste les datasets de l'utilisateur (filtrage par nom ou statut) |
| `get_dataset_detail(dataset_name, start, page_length, search, order_by, order_dir)` | Retourne les données paginées + colonnes + KPI + graphiques |
| `rename_dataset(dataset_name, new_name, description, tags)` | Met à jour les métadonnées |
| `export_clean_dataset(dataset_name)` | Exporte les données nettoyées en .xlsx |
| `delete_dataset(dataset_name)` | Suppression en cascade (dashboards, analyses IA, favoris, tables SQL) |
| `get_dataset_kpis(dataset_name)` | Retourne la liste des KPI avec leurs valeurs calculées |
| `get_dataset_charts(dataset_name)` | Retourne les définitions de graphiques avec données pré-calculées |

**Champs du DocType `BI Dataset` :**

| Champ | Type | Description |
|---|---|---|
| `dataset_name` | Data | Nom unique du dataset |
| `description` | Small Text | Description optionnelle |
| `tags` | Data | Tags de recherche |
| `status` | Select | Draft \| Processing \| Ready \| Failed |
| `source_file` | Link (File) | Fichier Excel source |
| `import_job` | Link (BI Import Job) | Lien vers le job d'importation |
| `suggested_dashboard` | Link (BI Dashboard) | Dashboard auto-généré |
| `row_count` | Int | Nombre de lignes (lecture seule) |
| `column_count` | Int | Nombre de colonnes (lecture seule) |
| `raw_table` | Data | Nom de la table brute SQL |
| `clean_table` | Data | Nom de la table nettoyée SQL |
| `fact_table` | Data | Nom de la table de faits SQL |
| `warehouse_model_json` | Long Text | Schéma analytique en JSON |
| `columns` | Table | Table enfant BI Dataset Column |

**Méthodes de classe `BIDataset` (`bi_dataset.py`) :**
- `validate()` — définit le statut par défaut
- `on_trash()` — suppression en cascade des dashboards, analyses IA, favoris et tables SQL

---

### 3.4 Génération automatique de tableaux de bord

**Objectif :** Créer automatiquement un dashboard de type "System Suggested" après chaque importation réussie, en fonction des colonnes détectées.

**Acteurs :** Système BI Studio (déclenchement automatique)

**Fichiers impliqués :**
- `services/suggestion_engine.py`
- `api/dataset.py` — `generate_suggested_dashboard(dataset_name)`
- DocTypes : `BI Dashboard`, `BI Dashboard Widget`, `BI KPI Definition`, `BI Chart Definition`

**Règles de suggestion (`suggestion_engine.py`) :**

| Scénario détecté | KPI générés | Graphiques générés |
|---|---|---|
| Date + Numérique | Top 5 sommes des colonnes numériques | Line chart (évolution temporelle) |
| Catégorie + Numérique | Top 5 sommes des colonnes numériques | Bar chart (top 10), Donut si ≤ 8 valeurs |
| Numérique uniquement | — | Histogram |
| 2 Numériques + Catégorie ou Date | — | Combined chart (double axe) |

**Fonctions principales :**

| Fonction | Description |
|---|---|
| `generate_definitions(dataset_doc, profiles)` | Crée les définitions KPI et Chart |
| `create_chart_definition(...)` | Fabrique une définition de graphique individuelle |
| `generate_suggested_dashboard(dataset_doc, import_job)` | Assemble le dashboard complet |
| `default_layout(widgets)` | Génère le layout : 5 cartes KPI + grille |
| `unique_dashboard_name(base)` | Évite les collisions de noms |

---

### 3.5 Création de tableaux de bord personnalisés

**Objectif :** Permettre à l'utilisateur de créer manuellement un tableau de bord en choisissant un dataset source, en ajoutant des widgets et en les configurant.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `api/dashboard.py` — `create_dashboard()`
- `bi_studio.js` — classe `BIStudioApp`, méthodes `renderDashboardBuilder()` et `renderDashboards()`
- DocTypes : `BI Dashboard`, `BI Dashboard Widget`

**Champs du DocType `BI Dashboard` :**

| Champ | Type | Description |
|---|---|---|
| `dashboard_name` | Data | Nom unique du dashboard |
| `description` | Small Text | Description optionnelle |
| `dataset` | Link (BI Dataset) | Dataset source (requis) |
| `dashboard_type` | Select | System Suggested \| User Created |
| `is_system_suggested` | Check | Flag booléen (lecture seule) |
| `is_user_created` | Check | Flag booléen (lecture seule) |
| `widgets` | Table | Table enfant BI Dashboard Widget |
| `widgets_json` | Long Text | Configuration complète des widgets (JSON) |
| `filters_json` | Long Text | État des filtres actifs (JSON) |
| `layout_json` | Long Text | Layout de la grille et positions KPI (JSON) |

**Routes frontend :**
- `/desk/bi_studio/dashboard-builder/new` — création d'un nouveau dashboard
- `/desk/bi_studio/dashboard-builder/new/{dataset_name}` — création pour un dataset donné
- `/desk/bi_studio/dashboard-builder/{name}` — édition d'un dashboard existant

---

### 3.6 Gestion des widgets

**Objectif :** Permettre l'ajout, la suppression, la configuration et la gestion du positionnement des widgets dans la grille du tableau de bord.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `api/dashboard.py` — `save_widget_config()`, `get_chart_data()`
- `bi_studio.js` — méthodes du builder
- DocType : `BI Dashboard Widget`

**Types de widgets supportés :**

| Type | Description |
|---|---|
| KPI Card | Affichage d'une métrique unique (valeur calculée) |
| Chart | Visualisation graphique (Bar, Line, Pie, Donut, Histogram, Gauge, Combined) |
| Table | Grille de données tabulaires |
| Text | Bloc de texte statique |

**Champs du DocType `BI Dashboard Widget` :**

| Champ | Type | Description |
|---|---|---|
| `widget_name` | Data | Nom affiché |
| `widget_type` | Select | KPI \| Chart \| Table \| Text |
| `chart_type` | Select | Type de graphique si applicable |
| `value_field` | Data | Colonne métrique |
| `category_field` | Data | Colonne de regroupement |
| `calculation_type` | Select | Fonction d'agrégation |
| `display_order` | Int | Ordre d'affichage |
| `visible` | Check | Visibilité |
| `filters_json` | Long Text | Filtres spécifiques au widget |
| `options_json` | Long Text | Configuration étendue |

---

### 3.7 Gestion des KPI

**Objectif :** Calculer et afficher des indicateurs clés de performance à partir des données du dataset.

**Acteurs :** Utilisateur standard, Administrateur, Système BI Studio

**Fichiers impliqués :**
- `services/query.py` — `get_kpi_value()`
- `api/dataset.py` — `get_dataset_kpis()`
- DocType : `BI KPI Definition`

**Champs du DocType `BI KPI Definition` :**

| Champ | Type | Description |
|---|---|---|
| `dataset` | Link (BI Dataset) | Dataset parent (requis) |
| `label` | Data | Libellé affiché (requis) |
| `source_column` | Data | Colonne analysée (requise) |
| `calculation_type` | Select | SUM \| AVG \| MIN \| MAX \| COUNT \| COUNT DISTINCT |
| `format_type` | Select | Number \| Currency \| Percent |
| `display_order` | Int | Ordre d'affichage |
| `value_json` | Long Text | Valeur calculée en cache |

**Calculs supportés (`config.py`) :**

```python
SUPPORTED_CALCULATIONS = {
    "Total":          "SUM",
    "Moyenne":        "AVG",
    "Minimum":        "MIN",
    "Maximum":        "MAX",
    "Nombre":         "COUNT",
    "Nombre unique":  "COUNT DISTINCT",
}
```

**Fonction `get_kpi_value()` (`query.py`) :** Exécute une requête SQL d'agrégation directement sur la table de faits (`bi_fact_*`) de la base de données analytique.

---

### 3.8 Gestion des graphiques et tableaux

**Objectif :** Créer et configurer des visualisations de données de différents types.

**Acteurs :** Utilisateur standard, Administrateur, Système BI Studio

**Fichiers impliqués :**
- `services/query.py` — `get_chart_data()`, `get_histogram_data()`
- `api/dashboard.py` — `get_chart_data()`
- `bi_studio.js` — rendu Chart.js
- DocType : `BI Chart Definition`

**Types de graphiques supportés (`config.py`) :**

```python
SUPPORTED_CHART_TYPES = [
    "Bar", "Line", "Pie", "Donut",
    "Histogram", "Gauge", "Combined", "Table", "KPI Card"
]
```

**Champs du DocType `BI Chart Definition` :**

| Champ | Type | Description |
|---|---|---|
| `dataset` | Link (BI Dataset) | Dataset parent |
| `title` | Data | Titre du graphique |
| `chart_type` | Select | Type de graphique |
| `category_field` | Data | Colonne axe X / regroupement |
| `value_field` | Data | Colonne métrique (requise) |
| `secondary_value_field` | Data | Deuxième métrique (graphique Combined) |
| `calculation_type` | Select | Fonction d'agrégation |
| `top_n` | Int | Limite aux N premières valeurs (défaut : 10) |
| `config_json` | Long Text | Paramètres de configuration |
| `data_preview_json` | Long Text | Labels et valeurs pré-calculés |

**Fonctions de requête (`query.py`) :**

| Fonction | Description |
|---|---|
| `get_chart_data(dataset_doc, widget)` | Retourne `{labels, values}` pour le rendu |
| `get_histogram_data(dataset_doc, widget)` | Algorithme de découpage en intervalles (4–10 buckets selon √(n lignes)) |
| `calculation_sql(calculation_type, value_field)` | Mappe vers les fonctions MySQL |

**Sécurité des requêtes :** Tous les identifiants sont encadrés de backticks, toutes les valeurs sont paramétrisées avec des `%s`.

---

### 3.9 Gestion des filtres

**Objectif :** Permettre aux utilisateurs d'appliquer des filtres aux données affichées dans les widgets et les tableaux de bord.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `api/dashboard.py` — `update_dashboard()`
- DocTypes : `BI Dashboard` (champ `filters_json`), `BI Dashboard Widget` (champ `filters_json`)

**Architecture des filtres :**
- **Filtres globaux :** Stockés dans `BI Dashboard.filters_json`, appliqués à l'ensemble du dashboard
- **Filtres par widget :** Stockés dans `BI Dashboard Widget.filters_json`, spécifiques à chaque widget

Les filtres sont persistés sous forme de JSON. La logique de filtrage est appliquée côté serveur lors de l'exécution des requêtes SQL sur la table de faits.

---

### 3.10 Analyse par intelligence artificielle

**Objectif :** Générer automatiquement des interprétations textuelles d'un tableau de bord via l'API Cohere.

**Acteurs :** Utilisateur standard, Administrateur, API Cohere (système externe)

**Fichiers impliqués :**
- `api/ai.py`
- `services/cohere_service.py`
- DocType : `BI AI Analysis`

**Pipeline d'analyse IA (`cohere_service.py`) :**

| Fonction | Description |
|---|---|
| `build_dashboard_summary(dashboard)` | Extrait les valeurs KPI et données graphiques du dashboard |
| `build_prompt(summary)` | Construit le prompt détaillé pour Cohere |
| `call_cohere(api_key, prompt)` | Envoie la requête HTTP POST à l'API Cohere (`command-a-03-2025`) |
| `parse_response(response_text)` | Extrait le JSON depuis les blocs de code de la réponse |
| `analyze_dashboard_with_cohere(dashboard_name)` | Orchestre le flux complet et persiste le résultat |

**Paramètres d'appel Cohere :**
- Modèle : `command-a-03-2025`
- Température : 0.2 (génération déterministe)
- Timeout : 60 secondes

**Champs de la réponse JSON attendue de Cohere :**

```json
{
  "title": "...",
  "summary_short": "...",
  "summary_detailed": "...",
  "kpi_interpretation": "...",
  "chart_interpretation": "...",
  "trends": "...",
  "anomalies": "...",
  "recommendations": "...",
  "suggested_kpis": "...",
  "suggested_charts": "...",
  "conclusion": "...",
  "confidence_level": "Moyen | Haut | Bas"
}
```

**Sécurité :** La clé API Cohere est lue depuis la variable d'environnement `COHERE_API_KEY`, jamais exposée au frontend.

**Champs du DocType `BI AI Analysis` :**

| Champ | Type | Modifiable par l'utilisateur |
|---|---|---|
| `analysis_name` | Data | Oui |
| `dashboard` | Link (BI Dashboard) | Non (lecture seule) |
| `dataset` | Link (BI Dataset) | Non (lecture seule) |
| `generated_by` | Link (User) | Non (lecture seule) |
| `generated_at` | Datetime | Non (lecture seule) |
| `summary_short` | Text | Non (lecture seule) |
| `summary_detailed` | Long Text | Non (lecture seule) |
| `kpi_interpretation` | Long Text | Non (lecture seule) |
| `chart_interpretation` | Long Text | Non (lecture seule) |
| `trends` | Long Text | Non (lecture seule) |
| `anomalies` | Long Text | Non (lecture seule) |
| `recommendations` | Long Text | Non (lecture seule) |
| `suggested_kpis` | Long Text | Non (lecture seule) |
| `suggested_charts` | Long Text | Non (lecture seule) |
| `conclusion` | Long Text | Non (lecture seule) |
| `confidence_level` | Select | Non (lecture seule) |
| `response_json` | Long Text | Non (lecture seule) |

---

### 3.11 Tableau de bord administrateur

**Objectif :** Permettre aux administrateurs de suivre l'activité globale de la plateforme.

**Acteurs :** Administrateur uniquement

**Fichiers impliqués :**
- `api/admin.py`
- `bi_studio.js` — `renderAdminRoute()`

**Endpoints admin (`api/admin.py`) :**

| Fonction | Description |
|---|---|
| `get_admin_dashboard_summary()` | Statistiques globales : total datasets, dashboards, analyses IA, utilisateurs actifs |
| `get_imports_over_time(group_by, date_from, date_to)` | Données de tendance des importations |
| `get_all_datasets()` | Liste tous les datasets (tous utilisateurs) |
| `get_all_dashboards()` | Liste tous les dashboards (tous utilisateurs) |
| `get_all_ai_analyses()` | Liste toutes les analyses IA (tous utilisateurs) |
| `get_recent_imports(limit)` | Importations récentes avec leur statut |
| `admin_delete_dataset(dataset_name)` | Suppression admin de dataset |
| `admin_delete_dashboard(dashboard_name)` | Suppression admin de dashboard |
| `admin_delete_ai_analysis(analysis_name)` | Suppression admin d'analyse IA |

**Routes frontend admin :**
- `/desk/bi_studio/admin` — tableau de bord de synthèse
- `/desk/bi_studio/admin/datasets` — liste globale des datasets
- `/desk/bi_studio/admin/dashboards` — liste globale des dashboards
- `/desk/bi_studio/admin/ai-analyses` — liste globale des analyses IA
- `/desk/bi_studio/admin/import-jobs` — historique des importations

---

### 3.12 Exportation et partage

**Objectif :** Permettre l'exportation des datasets nettoyés et des tableaux de bord.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `services/export.py`
- `api/dataset.py` — `export_clean_dataset()`
- `api/dashboard.py` — `export_dashboard_png()`

**Fonctions d'export (`export.py`) :**

| Fonction | Description |
|---|---|
| `export_clean_dataset_file(dataset_name)` | Pandas → Excel via openpyxl, retourne `{file_url, file_name}` |
| `save_dashboard_png(dashboard_name, image_data)` | Décode le PNG base64 reçu du frontend → fichier Frappe privé |

**Formats supportés :**
- Dataset : `.xlsx` (`ALLOWED_DATASET_EXPORT_EXTENSIONS`)
- Dashboard : `.png` (`ALLOWED_DASHBOARD_EXPORT_EXTENSIONS`)

Les fichiers exportés sont créés comme pièces jointes privées (`is_private=1`) dans le gestionnaire de fichiers Frappe.

---

### 3.13 Favoris et personnalisation

**Objectif :** Permettre à l'utilisateur de marquer et d'accéder rapidement à ses éléments préférés.

**Acteurs :** Utilisateur standard, Administrateur

**Fichiers impliqués :**
- `api/favorites.py`
- DocType : `BI Favorite`

**Endpoints (`favorites.py`) :**

| Fonction | Description |
|---|---|
| `toggle_favorite(reference_doctype, reference_name)` | Ajoute ou supprime un favori (bascule) |
| `get_favorites()` | Liste les favoris de l'utilisateur courant |

**Champs du DocType `BI Favorite` :**

| Champ | Description |
|---|---|
| `user` | Utilisateur propriétaire du favori |
| `reference_doctype` | Type de l'élément : BI Dataset \| BI Dashboard \| BI AI Analysis |
| `reference_name` | Nom de l'élément référencé (Dynamic Link) |
| `label` | Libellé capturé automatiquement |
| `favorited_at` | Horodatage de création |

**Contraintes (`bi_favorite.py`) :**
- Méthode `validate()` : empêche les doublons (même utilisateur + même référence) et n'autorise que les DocTypes supportés.

**Route frontend :** `/desk/bi_studio/favorites`

---

### 3.14 Actualisation des données

**Objectif :** Rafraîchir les données affichées dans les widgets et tableaux de bord.

**Acteurs :** Utilisateur standard, Administrateur

**Mécanisme :**
Les données des KPI et graphiques sont recalculées à chaque appel de `get_dashboard_detail()` (endpoint `api/dashboard.py`). Aucun mécanisme de cache serveur persistant n'est identifié dans le code source : chaque consultation du dashboard déclenche l'exécution des requêtes SQL sur la table de faits en temps réel.

La régénération du dashboard suggéré est disponible via `generate_suggested_dashboard(dataset_name)`.

---

## 4. Description textuelle des cas d'utilisation

### 4.1 Se connecter à BI Studio

- **Acteur principal :** Utilisateur / Administrateur
- **Objectif :** Accéder à la plateforme BI Studio
- **Préconditions :** L'utilisateur possède un compte Frappe actif avec le rôle "User du wizio" ou "System Manager"
- **Scénario nominal :**
  1. L'utilisateur accède à l'URL `/desk/bi_studio`
  2. Le framework Frappe vérifie la session via `ensure_authenticated()`
  3. L'application SPA (`bi_studio.js`) est chargée
  4. La page d'accueil est affichée avec les statistiques récentes
- **Scénarios alternatifs :** Si l'utilisateur n'est pas connecté, Frappe redirige vers la page de connexion standard
- **Postconditions :** L'utilisateur accède à l'interface BI Studio selon son rôle

---

### 4.2 Importer un jeu de données

- **Acteur principal :** Utilisateur
- **Objectif :** Charger un fichier Excel dans la plateforme pour en créer un dataset analytique
- **Préconditions :** L'utilisateur est authentifié ; le fichier est au format .xlsx ou .xls ; le fichier contient au maximum 1 000 lignes de données
- **Scénario nominal :**
  1. L'utilisateur sélectionne un fichier depuis l'interface
  2. Le système exécute `preview_dataset()` pour afficher un aperçu de 20 lignes
  3. L'utilisateur saisit le nom du dataset, une description et des tags optionnels
  4. L'utilisateur confirme l'importation
  5. Le système exécute `import_dataset()` :
     a. Validation de l'extension
     b. Lecture du fichier Excel via Pandas
     c. Nettoyage et profilage des colonnes
     d. Création des tables SQL (`bi_raw_*`, `bi_clean_*`, `bi_fact_*`, `bi_dim_*`)
     e. Création des enregistrements DocType (BI Dataset, BI Import Job, BI Dataset Column, etc.)
     f. Génération automatique du dashboard suggéré
  6. Le statut du dataset passe à "Ready"
  7. L'utilisateur est redirigé vers le dashboard suggéré
- **Scénarios alternatifs :**
  - Fichier au mauvais format : message d'erreur, import annulé
  - Fichier dépassant 1 000 lignes : erreur de validation
  - Erreur de lecture Excel : statut "Failed" sur BI Import Job
- **Postconditions :** Un dataset "Ready" est disponible, un dashboard suggéré est créé

---

### 4.3 Consulter les datasets

- **Acteur principal :** Utilisateur, Administrateur
- **Objectif :** Parcourir et accéder aux jeux de données disponibles
- **Préconditions :** L'utilisateur est authentifié
- **Scénario nominal :**
  1. L'utilisateur navigue vers `/desk/bi_studio/datasets`
  2. Le système appelle `get_datasets()` avec filtrage par propriétaire
  3. La liste des datasets est affichée avec nom, statut, date, nombre de lignes/colonnes
  4. L'utilisateur sélectionne un dataset
  5. Le système appelle `get_dataset_detail()` avec pagination
  6. Les données, colonnes, KPI et graphiques sont affichés
- **Scénarios alternatifs :** Recherche par nom ou statut possible via les paramètres de `get_datasets()`
- **Postconditions :** L'utilisateur visualise les données et méta-informations du dataset

---

### 4.4 Générer un tableau de bord suggéré

- **Acteur principal :** Système BI Studio
- **Objectif :** Créer automatiquement un dashboard adapté au contenu du dataset importé
- **Préconditions :** L'importation d'un dataset s'est terminée avec succès
- **Scénario nominal :**
  1. À la fin du pipeline ETL, le système appelle `generate_suggested_dashboard()`
  2. Le moteur de suggestion analyse les profils de colonnes
  3. Des définitions KPI et Chart sont créées selon les règles de suggestion
  4. Un DocType `BI Dashboard` de type "System Suggested" est créé
  5. Le layout par défaut est généré (5 cartes KPI + grille)
  6. Le champ `suggested_dashboard` du BI Dataset est mis à jour
- **Postconditions :** Un dashboard "System Suggested" est disponible et visible par l'utilisateur

---

### 4.5 Créer un tableau de bord personnalisé

- **Acteur principal :** Utilisateur
- **Objectif :** Construire manuellement un tableau de bord selon ses besoins
- **Préconditions :** Au moins un dataset "Ready" est disponible
- **Scénario nominal :**
  1. L'utilisateur navigue vers `/desk/bi_studio/dashboard-builder/new`
  2. Il choisit un dataset source
  3. Il saisit le nom et la description du dashboard
  4. Il ajoute des widgets en les configurant (type, colonnes, calcul)
  5. Il organise les widgets dans la grille
  6. Il enregistre via `create_dashboard()`
  7. Le dashboard de type "User Created" est persisté
- **Postconditions :** Un nouveau dashboard "User Created" est disponible dans la liste

---

### 4.6 Modifier un tableau de bord

- **Acteur principal :** Utilisateur
- **Objectif :** Mettre à jour le contenu ou les métadonnées d'un dashboard existant
- **Préconditions :** L'utilisateur est propriétaire du dashboard
- **Scénario nominal :**
  1. L'utilisateur ouvre le builder via `/desk/bi_studio/dashboard-builder/{name}`
  2. Il modifie les widgets, le layout, les filtres ou les métadonnées
  3. Il enregistre via `update_dashboard()`
- **Postconditions :** Les modifications sont persistées dans BI Dashboard

---

### 4.7 Supprimer un tableau de bord

- **Acteur principal :** Utilisateur, Administrateur
- **Objectif :** Supprimer un dashboard et ses données associées
- **Préconditions :** L'utilisateur est propriétaire ou administrateur
- **Scénario nominal :**
  1. L'utilisateur demande la suppression via `delete_dashboard()`
  2. La méthode `on_trash()` de `BIDashboard` déclenche la suppression en cascade :
     - Suppression de toutes les analyses BI AI Analysis liées
     - Suppression des favoris BI Favorite référençant ce dashboard
  3. Le dashboard est supprimé
- **Postconditions :** Le dashboard et ses analyses IA sont supprimés

---

### 4.8 Gérer les widgets

- **Acteur principal :** Utilisateur
- **Objectif :** Administrer l'ensemble des widgets d'un tableau de bord
- **Préconditions :** Le dashboard est ouvert en mode édition (builder)
- **Actions disponibles :** Ajout, suppression, configuration, réorganisation, visibilité

---

### 4.9 Ajouter un widget

- **Acteur principal :** Utilisateur
- **Objectif :** Insérer un nouveau widget dans la grille du dashboard
- **Préconditions :** Le builder est ouvert avec un dataset source actif
- **Scénario nominal :**
  1. L'utilisateur sélectionne le type de widget (KPI, Chart, Table, Text)
  2. Il configure les paramètres (colonne source, calcul, type de graphique)
  3. Le widget est ajouté à la grille avec un `display_order` attribué
  4. L'utilisateur sauvegarde via `save_widget_config()`
- **Postconditions :** Le widget est persisté dans `BI Dashboard Widget`

---

### 4.10 Supprimer un widget

- **Acteur principal :** Utilisateur
- **Objectif :** Retirer un widget du dashboard
- **Préconditions :** Le builder est ouvert ; le widget existe
- **Scénario nominal :**
  1. L'utilisateur supprime le widget dans l'interface
  2. La configuration mise à jour est envoyée via `save_widget_config()`
- **Postconditions :** Le widget est retiré de `widgets_json`

---

### 4.11 Déplacer un widget

- **Acteur principal :** Utilisateur
- **Objectif :** Réorganiser les widgets par glisser-déposer
- **Préconditions :** Le builder est ouvert
- **Scénario nominal :**
  1. L'utilisateur glisse le widget vers une nouvelle position dans la grille
  2. Le `layout_json` est mis à jour dans le frontend
  3. La sauvegarde persiste la nouvelle disposition via `update_dashboard()`
- **Postconditions :** Le `layout_json` reflète la nouvelle position

---

### 4.12 Redimensionner un widget

- **Acteur principal :** Utilisateur
- **Objectif :** Modifier les dimensions d'un widget dans la grille
- **Préconditions :** Le builder est ouvert
- **Scénario nominal :**
  1. L'utilisateur redimensionne le widget
  2. Le `layout_json` est mis à jour
  3. La sauvegarde persiste les nouvelles dimensions
- **Postconditions :** La taille du widget est mise à jour dans `layout_json`

---

### 4.13 Configurer un KPI

- **Acteur principal :** Utilisateur
- **Objectif :** Paramétrer un indicateur clé de performance
- **Préconditions :** Un widget de type KPI Card est en cours de configuration
- **Scénario nominal :**
  1. L'utilisateur choisit la colonne source (`source_column`)
  2. Il sélectionne le type de calcul (Total, Moyenne, Minimum, Maximum, Nombre, Nombre unique)
  3. Il choisit le format d'affichage (Number, Currency, Percent)
  4. La valeur est calculée via `get_kpi_value()` lors de l'affichage
- **Postconditions :** Le KPI est configuré et sa valeur calculée s'affiche dans la carte

---

### 4.14 Ajouter un graphique

- **Acteur principal :** Utilisateur
- **Objectif :** Insérer et configurer un widget de visualisation graphique
- **Préconditions :** Le builder est ouvert ; le dataset contient des colonnes adaptées
- **Scénario nominal :**
  1. L'utilisateur sélectionne le type "Chart"
  2. Il choisit le type de graphique (Bar, Line, Pie, Donut, Histogram, Gauge, Combined)
  3. Il configure les colonnes catégorie et valeur, le calcul, le top N
  4. Les données sont calculées via `get_chart_data()` ou `get_histogram_data()`
  5. Le graphique est rendu avec Chart.js
- **Postconditions :** Le graphique est configuré et affiché dans le dashboard

---

### 4.15 Ajouter un tableau

- **Acteur principal :** Utilisateur
- **Objectif :** Insérer un widget de type grille de données
- **Préconditions :** Le builder est ouvert
- **Scénario nominal :**
  1. L'utilisateur sélectionne le type "Table"
  2. Il configure les colonnes à afficher et la pagination
  3. Les données sont récupérées via `get_clean_rows()`
- **Postconditions :** Le tableau de données est affiché dans le dashboard

---

### 4.16 Appliquer des filtres

- **Acteur principal :** Utilisateur
- **Objectif :** Restreindre les données affichées selon des critères définis
- **Préconditions :** Un dashboard est affiché ; des colonnes de catégorie ou de date sont disponibles
- **Scénario nominal :**
  1. L'utilisateur applique un filtre global ou un filtre sur un widget
  2. Les paramètres sont stockés dans `filters_json` (niveau dashboard ou widget)
  3. Les requêtes SQL intègrent les conditions de filtrage
  4. Les widgets sont rafraîchis avec les données filtrées
- **Postconditions :** Les données affichées reflètent les filtres appliqués

---

### 4.17 Générer une interprétation IA

- **Acteur principal :** Utilisateur
- **Objectif :** Obtenir une analyse textuelle automatique du tableau de bord
- **Préconditions :** Un dashboard est affiché avec des données ; la clé API Cohere est configurée dans les variables d'environnement
- **Scénario nominal :**
  1. L'utilisateur déclenche l'analyse via l'interface
  2. Le système appelle `analyze_dashboard()` (`api/ai.py`)
  3. `build_dashboard_summary()` collecte les valeurs KPI et données graphiques
  4. `build_prompt()` construit le prompt pour Cohere
  5. `call_cohere()` envoie la requête à l'API (timeout : 60 s)
  6. `parse_response()` extrait le JSON de la réponse
  7. Un enregistrement `BI AI Analysis` est créé et persisté
  8. L'utilisateur est redirigé vers la page de l'analyse
- **Scénarios alternatifs :** Timeout ou erreur API : message d'erreur, aucun enregistrement créé
- **Postconditions :** Une analyse BI AI Analysis est disponible et accessible

---

### 4.18 Consulter le tableau de bord administrateur

- **Acteur principal :** Administrateur
- **Objectif :** Surveiller l'activité globale de la plateforme
- **Préconditions :** L'utilisateur possède le rôle Administrator ou System Manager
- **Scénario nominal :**
  1. L'administrateur navigue vers `/desk/bi_studio/admin`
  2. Le système vérifie le rôle via `ensure_admin()`
  3. `get_admin_dashboard_summary()` retourne les statistiques globales
  4. Les statistiques s'affichent : total datasets, dashboards, analyses IA, utilisateurs actifs
  5. L'administrateur peut consulter les listes détaillées et l'historique des importations
- **Postconditions :** L'administrateur dispose d'une vue complète de l'activité

---

### 4.19 Exporter un tableau de bord

- **Acteur principal :** Utilisateur
- **Objectif :** Télécharger le tableau de bord sous forme d'image PNG
- **Préconditions :** Le dashboard est affiché dans le visualiseur
- **Scénario nominal :**
  1. L'utilisateur déclenche l'export
  2. Le frontend capture le rendu de la page et génère un PNG en base64
  3. `export_dashboard_png()` est appelé avec l'image encodée
  4. `save_dashboard_png()` décode et persiste le fichier dans Frappe (privé)
  5. L'URL de téléchargement est retournée à l'utilisateur
- **Postconditions :** Un fichier PNG est disponible en téléchargement

---

### 4.20 Ajouter un tableau de bord aux favoris

- **Acteur principal :** Utilisateur
- **Objectif :** Marquer un élément (dataset, dashboard ou analyse IA) comme favori
- **Préconditions :** L'utilisateur est authentifié
- **Scénario nominal :**
  1. L'utilisateur active le bouton favori sur l'élément
  2. `toggle_favorite()` est appelé avec le doctype et le nom de l'élément
  3. Si l'élément n'est pas encore favori, un `BI Favorite` est créé
  4. Si l'élément est déjà favori, il est supprimé (bascule)
- **Postconditions :** L'état des favoris est mis à jour ; l'élément apparaît ou disparaît de `/desk/bi_studio/favorites`

---

### 4.21 Actualiser un tableau de bord

- **Acteur principal :** Utilisateur
- **Objectif :** Rafraîchir les données affichées dans le tableau de bord
- **Préconditions :** Un dashboard est affiché
- **Scénario nominal :**
  1. L'utilisateur déclenche l'actualisation
  2. `get_dashboard_detail()` est rappelé
  3. Pour chaque widget visible, les requêtes SQL sont réexécutées sur la table de faits
  4. Les valeurs et graphiques sont mis à jour dans l'interface
- **Postconditions :** Les données affichées reflètent l'état courant de la base de données

---

## 5. Diagramme global des cas d'utilisation

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome
skinparam packageStyle rectangle

actor "Utilisateur" as U
actor "Administrateur" as A
actor "API Cohere" as AI
actor "Base de données\nFrappe/MySQL" as DB

A --|> U

rectangle "BI Studio" {

    package "Authentification" {
        usecase "Se connecter" as UC_LOGIN
    }

    package "Gestion des datasets" {
        usecase "Importer un dataset" as UC_IMPORT
        usecase "Consulter les datasets" as UC_VIEW_DS
        usecase "Renommer / éditer un dataset" as UC_EDIT_DS
        usecase "Exporter un dataset (.xlsx)" as UC_EXPORT_DS
        usecase "Supprimer un dataset" as UC_DEL_DS
    }

    package "Gestion des dashboards" {
        usecase "Générer un dashboard suggéré" as UC_SUGGEST
        usecase "Créer un dashboard personnalisé" as UC_CREATE_DB
        usecase "Modifier un dashboard" as UC_EDIT_DB
        usecase "Supprimer un dashboard" as UC_DEL_DB
        usecase "Exporter un dashboard (.png)" as UC_EXPORT_DB
    }

    package "Gestion des widgets" {
        usecase "Ajouter un widget" as UC_ADD_W
        usecase "Supprimer un widget" as UC_DEL_W
        usecase "Configurer un KPI" as UC_KPI
        usecase "Ajouter un graphique" as UC_CHART
        usecase "Ajouter un tableau" as UC_TABLE
        usecase "Appliquer des filtres" as UC_FILTER
    }

    package "Analyse IA" {
        usecase "Générer une interprétation IA" as UC_AI
        usecase "Consulter une analyse IA" as UC_VIEW_AI
        usecase "Régénérer une analyse IA" as UC_REGEN_AI
    }

    package "Favoris" {
        usecase "Ajouter aux favoris" as UC_FAV
        usecase "Consulter les favoris" as UC_VIEW_FAV
    }

    package "Administration" {
        usecase "Consulter le tableau de bord admin" as UC_ADMIN
        usecase "Gérer tous les datasets" as UC_ADMIN_DS
        usecase "Gérer tous les dashboards" as UC_ADMIN_DB
        usecase "Consulter l'historique des imports" as UC_ADMIN_IMP
    }
}

U --> UC_LOGIN
U --> UC_IMPORT
U --> UC_VIEW_DS
U --> UC_EDIT_DS
U --> UC_EXPORT_DS
U --> UC_DEL_DS
U --> UC_SUGGEST
U --> UC_CREATE_DB
U --> UC_EDIT_DB
U --> UC_DEL_DB
U --> UC_EXPORT_DB
U --> UC_ADD_W
U --> UC_DEL_W
U --> UC_KPI
U --> UC_CHART
U --> UC_TABLE
U --> UC_FILTER
U --> UC_AI
U --> UC_VIEW_AI
U --> UC_REGEN_AI
U --> UC_FAV
U --> UC_VIEW_FAV

A --> UC_ADMIN
A --> UC_ADMIN_DS
A --> UC_ADMIN_DB
A --> UC_ADMIN_IMP

UC_AI --> AI : <<appel API>>
UC_REGEN_AI --> AI : <<appel API>>

UC_IMPORT --> DB : <<persiste>>
UC_CREATE_DB --> DB : <<persiste>>
UC_EDIT_DB --> DB : <<persiste>>
UC_AI --> DB : <<persiste>>

@enduml
```

---

## 6. Diagrammes de cas d'utilisation par module

### 6.1 Module Gestion des datasets

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome

actor "Utilisateur" as U
actor "Administrateur" as A

A --|> U

rectangle "Module : Gestion des datasets" {
    usecase "Prévisualiser un fichier Excel" as UC1
    usecase "Importer un dataset" as UC2
    usecase "Consulter la liste des datasets" as UC3
    usecase "Afficher le détail d'un dataset" as UC4
    usecase "Renommer / éditer un dataset" as UC5
    usecase "Exporter le dataset nettoyé (.xlsx)" as UC6
    usecase "Supprimer un dataset" as UC7
    usecase "Consulter les KPI du dataset" as UC8
    usecase "Consulter les graphiques du dataset" as UC9
}

U --> UC1
U --> UC2
U --> UC3
U --> UC4
U --> UC5
U --> UC6
U --> UC7
U --> UC8
U --> UC9

UC2 .> UC1 : <<include>>
UC4 .> UC8 : <<include>>
UC4 .> UC9 : <<include>>
UC7 .> UC2 : <<extend>>

@enduml
```

### 6.2 Module Gestion des dashboards

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome

actor "Utilisateur" as U
actor "Administrateur" as A
actor "Système BI Studio" as SYS

A --|> U

rectangle "Module : Gestion des dashboards" {
    usecase "Générer un dashboard suggéré" as UC1
    usecase "Créer un dashboard personnalisé" as UC2
    usecase "Consulter la liste des dashboards" as UC3
    usecase "Afficher un dashboard" as UC4
    usecase "Modifier un dashboard" as UC5
    usecase "Renommer un dashboard" as UC6
    usecase "Supprimer un dashboard" as UC7
    usecase "Exporter en PNG" as UC8
    usecase "Régénérer le dashboard suggéré" as UC9
}

U --> UC2
U --> UC3
U --> UC4
U --> UC5
U --> UC6
U --> UC7
U --> UC8

SYS --> UC1
U --> UC9

UC5 .> UC4 : <<extend>>
UC8 .> UC4 : <<include>>

@enduml
```

### 6.3 Module Gestion des widgets

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome

actor "Utilisateur" as U

rectangle "Module : Gestion des widgets" {
    usecase "Ajouter un widget KPI" as UC1
    usecase "Ajouter un graphique" as UC2
    usecase "Ajouter un tableau" as UC3
    usecase "Ajouter un texte" as UC4
    usecase "Supprimer un widget" as UC5
    usecase "Configurer un widget" as UC6
    usecase "Appliquer des filtres" as UC7
    usecase "Sauvegarder la configuration" as UC8
}

U --> UC1
U --> UC2
U --> UC3
U --> UC4
U --> UC5
U --> UC6
U --> UC7
U --> UC8

UC1 .> UC6 : <<include>>
UC2 .> UC6 : <<include>>
UC3 .> UC6 : <<include>>
UC6 .> UC8 : <<include>>

@enduml
```

### 6.4 Module Analyse IA

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome

actor "Utilisateur" as U
actor "API Cohere" as COHERE

rectangle "Module : Analyse IA" {
    usecase "Déclencher une analyse IA" as UC1
    usecase "Consulter une analyse IA" as UC2
    usecase "Régénérer une analyse IA" as UC3
    usecase "Renommer une analyse IA" as UC4
    usecase "Supprimer une analyse IA" as UC5
    usecase "Consulter la liste des analyses" as UC6
}

U --> UC1
U --> UC2
U --> UC3
U --> UC4
U --> UC5
U --> UC6

UC1 --> COHERE : <<appel API>>
UC3 --> COHERE : <<appel API>>

@enduml
```

### 6.5 Module Administration

```plantuml
@startuml
left to right direction
skinparam actorStyle awesome

actor "Administrateur" as A

rectangle "Module : Administration" {
    usecase "Consulter le tableau de bord global" as UC1
    usecase "Voir les statistiques globales" as UC2
    usecase "Voir les tendances d'importation" as UC3
    usecase "Gérer tous les datasets" as UC4
    usecase "Gérer tous les dashboards" as UC5
    usecase "Gérer toutes les analyses IA" as UC6
    usecase "Consulter l'historique des imports" as UC7
    usecase "Supprimer un dataset (admin)" as UC8
    usecase "Supprimer un dashboard (admin)" as UC9
    usecase "Supprimer une analyse IA (admin)" as UC10
}

A --> UC1
A --> UC4
A --> UC5
A --> UC6
A --> UC7

UC1 .> UC2 : <<include>>
UC1 .> UC3 : <<include>>
UC4 .> UC8 : <<extend>>
UC5 .> UC9 : <<extend>>
UC6 .> UC10 : <<extend>>

@enduml
```

---

## 7. Diagramme de classes global

```plantuml
@startuml
skinparam classAttributeIconSize 0
skinparam classFontStyle Bold

' ========================
' MODÈLE UTILISATEUR
' ========================
class User {
    +name : String
    +email : String
    +roles : List<Role>
}

class Role {
    +role_name : String
}

User "1" --> "*" Role

' ========================
' PIPELINE D'IMPORTATION
' ========================
class BIImportJob {
    +name : String
    +dataset : String
    +source_file : String
    +imported_by : String
    +status : String
    +started_at : Datetime
    +finished_at : Datetime
    +row_count : Int
    +column_count : Int
    +error_message : Text
}

class BIDataset {
    +name : String
    +dataset_name : String
    +description : Text
    +tags : String
    +status : String
    +source_file : String
    +import_job : String
    +suggested_dashboard : String
    +row_count : Int
    +column_count : Int
    +raw_table : String
    +clean_table : String
    +fact_table : String
    +warehouse_model_json : Text
    +validate()
    +on_trash()
}

class BIDatasetColumn {
    +column_label : String
    +column_name : String
    +data_type : String
    +is_numeric : Bool
    +is_category : Bool
    +is_date : Bool
    +distinct_count : Int
    +null_count : Int
    +sample_values_json : Text
}

BIDataset "1" *-- "*" BIDatasetColumn : columns
BIDataset "1" --> "0..1" BIImportJob : import_job

' ========================
' ENTREPÔT DE DONNÉES
' ========================
class BIWarehouseModel {
    +name : String
    +dataset : String
    +raw_table : String
    +clean_table : String
    +fact_table : String
    +model_json : LongText
    +relationships_json : LongText
}

class BIFactTable {
    +name : String
    +dataset : String
    +table_name : String
    +row_count : Int
    +numeric_columns_json : Text
    +date_columns_json : Text
    +category_columns_json : Text
}

class BIDimensionTable {
    +name : String
    +dataset : String
    +table_name : String
    +dimension_type : String
    +source_column : String
    +row_count : Int
}

BIDataset "1" --> "1" BIWarehouseModel
BIDataset "1" --> "1" BIFactTable
BIDataset "1" --> "*" BIDimensionTable

' ========================
' DÉFINITIONS ANALYTIQUES
' ========================
class BIKPIDefinition {
    +name : String
    +dataset : String
    +label : String
    +source_column : String
    +calculation_type : String
    +format_type : String
    +display_order : Int
    +value_json : Text
}

class BIChartDefinition {
    +name : String
    +dataset : String
    +title : String
    +chart_type : String
    +category_field : String
    +value_field : String
    +secondary_value_field : String
    +calculation_type : String
    +top_n : Int
    +config_json : Text
    +data_preview_json : Text
}

BIDataset "1" --> "*" BIKPIDefinition
BIDataset "1" --> "*" BIChartDefinition

' ========================
' DASHBOARDS ET WIDGETS
' ========================
class BIDashboard {
    +name : String
    +dashboard_name : String
    +description : Text
    +dataset : String
    +dashboard_type : String
    +is_system_suggested : Bool
    +is_user_created : Bool
    +generated_after_import : Bool
    +source_import_job : String
    +created_at : Datetime
    +widgets_json : LongText
    +filters_json : LongText
    +layout_json : LongText
    +validate()
    +on_trash()
}

class BIDashboardWidget {
    +name : String
    +widget_name : String
    +widget_type : String
    +chart_type : String
    +value_field : String
    +category_field : String
    +calculation_type : String
    +display_order : Int
    +visible : Bool
    +filters_json : Text
    +options_json : Text
}

BIDataset "1" --> "*" BIDashboard : dataset
BIDashboard "1" *-- "*" BIDashboardWidget : widgets

' ========================
' ANALYSE IA
' ========================
class BIAIAnalysis {
    +name : String
    +analysis_name : String
    +dashboard : String
    +dataset : String
    +generated_by : String
    +generated_at : Datetime
    +summary_short : Text
    +summary_detailed : LongText
    +kpi_interpretation : LongText
    +chart_interpretation : LongText
    +trends : LongText
    +anomalies : LongText
    +recommendations : LongText
    +suggested_kpis : LongText
    +suggested_charts : LongText
    +conclusion : LongText
    +confidence_level : String
    +response_json : LongText
    +validate()
    +on_trash()
}

BIDashboard "1" --> "*" BIAIAnalysis : dashboard

' ========================
' FAVORIS
' ========================
class BIFavorite {
    +name : String
    +user : String
    +reference_doctype : String
    +reference_name : String
    +label : String
    +favorited_at : Datetime
    +validate()
}

User "1" --> "*" BIFavorite : user
BIFavorite "*" --> "0..1" BIDataset
BIFavorite "*" --> "0..1" BIDashboard
BIFavorite "*" --> "0..1" BIAIAnalysis

@enduml
```

---

## 8. Diagrammes de classes par fonctionnalité

### 8.1 Diagramme de classes — Gestion des datasets

```plantuml
@startuml
skinparam classAttributeIconSize 0

class ETLService <<service>> {
    +validate_extension(file_name)
    +resolve_file(file_url, file_name)
    +read_excel_file(path)
    +preview_excel(file_url, file_name)
    +clean_dataframe(raw_df)
    +build_dataset_columns(dataset_doc, profiles)
    +create_import_job(file_doc)
}

class ColumnProfile <<dataclass>> {
    +label : String
    +name : String
    +data_type : String
    +is_numeric : Bool
    +is_category : Bool
    +is_date : Bool
    +distinct_count : Int
    +null_count : Int
    +sample_values : List
}

class WarehouseService <<service>> {
    +create_analytical_tables(dataset_doc, raw_df, clean_df, profiles)
    +create_dimension_tables(dataset_doc, clean_df, profiles)
    +create_fact_table(fact_table, clean_df, profiles, dimensions)
    +sync_warehouse_docs(dataset_doc, model, profile_by_name, row_count)
    +drop_dataset_tables(dataset_doc)
}

class NamingService <<service>> {
    +scrub_label(value)
    +dedupe_names(labels)
    +dataset_token(dataset_name)
    +table_name(prefix, dataset_name)
    +dimension_table_name(column_name, dataset_name)
    +quote_identifier(identifier)
}

class DatasetAPI <<controller>> {
    +preview_dataset(file_url, file_name)
    +import_dataset(file_url, file_name, dataset_name, description, tags)
    +get_datasets(search, status)
    +get_dataset_detail(dataset_name, ...)
    +rename_dataset(dataset_name, new_name, description, tags)
    +export_clean_dataset(dataset_name)
    +delete_dataset(dataset_name)
    +get_dataset_kpis(dataset_name)
    +get_dataset_charts(dataset_name)
}

class BIDataset {
    +dataset_name : String
    +status : String
    +row_count : Int
    +column_count : Int
    +raw_table : String
    +clean_table : String
    +fact_table : String
}

class BIDatasetColumn {
    +column_name : String
    +data_type : String
    +is_numeric : Bool
    +is_category : Bool
    +is_date : Bool
}

class BIImportJob {
    +status : String
    +row_count : Int
    +column_count : Int
    +error_message : Text
}

DatasetAPI --> ETLService : utilise
DatasetAPI --> WarehouseService : utilise
ETLService --> ColumnProfile : produit
ETLService --> BIDataset : met à jour
ETLService --> BIImportJob : crée
WarehouseService --> NamingService : utilise
BIDataset "1" *-- "*" BIDatasetColumn

@enduml
```

### 8.2 Diagramme de classes — Gestion des dashboards

```plantuml
@startuml
skinparam classAttributeIconSize 0

class DashboardAPI <<controller>> {
    +get_dashboards(search, dataset)
    +create_dashboard(dataset_name, ...)
    +update_dashboard(dashboard_name, ...)
    +rename_dashboard(dashboard_name, new_name)
    +get_dashboard_detail(dashboard_name)
    +delete_dashboard(dashboard_name)
    +export_dashboard_png(dashboard_name, image_data)
    +generate_suggested_dashboard(dataset_name)
    +get_chart_data(dataset_name, widget_json)
    +save_widget_config(dashboard_name, widgets_json)
}

class SuggestionEngine <<service>> {
    +generate_definitions(dataset_doc, profiles)
    +generate_suggested_dashboard(dataset_doc, import_job)
    +default_layout(widgets)
    +unique_dashboard_name(base)
}

class QueryService <<service>> {
    +get_kpi_value(dataset_doc, widget)
    +get_chart_data(dataset_doc, widget)
    +get_histogram_data(dataset_doc, widget)
    +get_clean_rows(dataset_doc, start, page_length, ...)
}

class ExportService <<service>> {
    +export_clean_dataset_file(dataset_name)
    +save_dashboard_png(dashboard_name, image_data)
}

class BIDashboard {
    +dashboard_name : String
    +dashboard_type : String
    +widgets_json : LongText
    +filters_json : LongText
    +layout_json : LongText
    +on_trash()
}

class BIDashboardWidget {
    +widget_type : String
    +chart_type : String
    +value_field : String
    +category_field : String
    +calculation_type : String
}

class BIDataset {
    +dataset_name : String
    +fact_table : String
}

DashboardAPI --> SuggestionEngine : utilise
DashboardAPI --> QueryService : utilise
DashboardAPI --> ExportService : utilise
BIDashboard "1" *-- "*" BIDashboardWidget
BIDashboard "*" --> "1" BIDataset

@enduml
```

### 8.3 Diagramme de classes — Gestion des widgets

```plantuml
@startuml
skinparam classAttributeIconSize 0

class BIDashboardWidget {
    +widget_name : String
    +widget_type : String
    +chart_type : String
    +value_field : String
    +category_field : String
    +calculation_type : String
    +display_order : Int
    +visible : Bool
    +filters_json : Text
    +options_json : Text
}

class QueryService <<service>> {
    +get_kpi_value(dataset_doc, widget)
    +get_chart_data(dataset_doc, widget)
    +get_histogram_data(dataset_doc, widget)
    +get_clean_rows(dataset_doc, ...)
    +calculation_sql(calculation_type, value_field)
    +validate_column(dataset_doc, column_name)
}

class BIKPIDefinition {
    +label : String
    +source_column : String
    +calculation_type : String
    +format_type : String
    +value_json : Text
}

class BIChartDefinition {
    +title : String
    +chart_type : String
    +category_field : String
    +value_field : String
    +top_n : Int
    +data_preview_json : Text
}

class BIDashboard {
    +widgets_json : LongText
    +layout_json : LongText
}

BIDashboard "1" *-- "*" BIDashboardWidget
BIDashboardWidget ..> QueryService : délègue le calcul
QueryService ..> BIKPIDefinition : lit la config
QueryService ..> BIChartDefinition : lit la config

note right of BIDashboardWidget
  widget_type :
  KPI Card | Chart | Table | Text
  
  chart_type :
  Bar | Line | Pie | Donut |
  Histogram | Gauge | Combined
end note

@enduml
```

### 8.4 Diagramme de classes — Analyse IA

```plantuml
@startuml
skinparam classAttributeIconSize 0

class AIAPI <<controller>> {
    +analyze_dashboard(dashboard_name)
    +regenerate_ai_analysis(analysis_name, dashboard_name)
    +get_ai_analyses(search)
    +get_ai_analysis_detail(analysis_name)
    +rename_ai_analysis(analysis_name, new_name)
    +delete_ai_analysis(analysis_name)
}

class CohereService <<service>> {
    +analyze_dashboard_with_cohere(dashboard_name)
    +build_dashboard_summary(dashboard)
    +build_prompt(summary)
    +call_cohere(api_key, prompt)
    +parse_response(response_text)
}

class BIAIAnalysis {
    +analysis_name : String
    +dashboard : String
    +dataset : String
    +generated_by : String
    +generated_at : Datetime
    +summary_short : Text
    +summary_detailed : LongText
    +kpi_interpretation : LongText
    +chart_interpretation : LongText
    +trends : LongText
    +anomalies : LongText
    +recommendations : LongText
    +suggested_kpis : LongText
    +suggested_charts : LongText
    +conclusion : LongText
    +confidence_level : String
    +response_json : LongText
    +validate()
    +on_trash()
}

class BIDashboard {
    +dashboard_name : String
    +widgets_json : LongText
}

class CohereAPI <<external>> {
    +POST /v2/chat
    model : command-a-03-2025
    temperature : 0.2
}

AIAPI --> CohereService : délègue
CohereService --> BIDashboard : lit les données
CohereService --> CohereAPI : appel HTTP POST
CohereService --> BIAIAnalysis : crée
BIAIAnalysis "*" --> "1" BIDashboard

@enduml
```

### 8.5 Diagramme de classes — Administration

```plantuml
@startuml
skinparam classAttributeIconSize 0

class AdminAPI <<controller>> {
    +get_admin_dashboard_summary()
    +get_imports_over_time(group_by, date_from, date_to)
    +get_all_datasets()
    +get_all_dashboards()
    +get_all_ai_analyses()
    +get_recent_imports(limit)
    +admin_delete_dataset(dataset_name)
    +admin_delete_dashboard(dashboard_name)
    +admin_delete_ai_analysis(analysis_name)
}

class PermissionsService <<service>> {
    +is_admin(user)
    +ensure_admin()
    +ensure_authenticated()
}

class BIDataset {
    +dataset_name : String
    +status : String
    +owner : String
    +row_count : Int
}

class BIDashboard {
    +dashboard_name : String
    +dashboard_type : String
    +owner : String
}

class BIAIAnalysis {
    +analysis_name : String
    +generated_by : String
    +generated_at : Datetime
}

class BIImportJob {
    +status : String
    +imported_by : String
    +started_at : Datetime
    +row_count : Int
}

AdminAPI --> PermissionsService : vérifie le rôle admin
AdminAPI --> BIDataset : agrège
AdminAPI --> BIDashboard : agrège
AdminAPI --> BIAIAnalysis : agrège
AdminAPI --> BIImportJob : agrège

note top of AdminAPI
  Tous les endpoints
  nécessitent le rôle
  Administrator ou
  System Manager
end note

@enduml
```

---

## 9. Diagrammes de séquence

### 9.1 Importation d'un dataset

```plantuml
@startuml
skinparam sequenceArrowThickness 2
skinparam participantFontStyle Bold

actor "Utilisateur" as U
participant "bi_studio.js\n(Frontend)" as FE
participant "api/dataset.py\n(import_dataset)" as API
participant "services/etl.py" as ETL
participant "services/warehouse.py" as WH
participant "services/suggestion_engine.py" as SE
database "MySQL\n(Frappe DB)" as DB

U -> FE : Sélectionne le fichier Excel\net confirme l'import
FE -> API : POST import_dataset(file_url, file_name,\ndataset_name, description, tags)

API -> ETL : validate_extension(file_name)
ETL --> API : OK

API -> ETL : resolve_file(file_url, file_name)
ETL --> API : file_doc

API -> ETL : read_excel_file(path)
ETL --> API : raw_df (max 1000 lignes)

API -> ETL : clean_dataframe(raw_df)
ETL --> API : clean_df, profiles (ColumnProfile[])

API -> DB : Crée BI Dataset (status="Processing")
API -> DB : Crée BI Import Job (status="Running")
API -> ETL : build_dataset_columns(dataset_doc, profiles)
ETL -> DB : Crée BI Dataset Column (*)

API -> WH : create_analytical_tables(dataset_doc, raw_df, clean_df, profiles)
WH -> DB : CREATE TABLE bi_raw_*
WH -> DB : CREATE TABLE bi_clean_*
WH -> DB : CREATE TABLE bi_dim_* (categories & dates)
WH -> DB : CREATE TABLE bi_fact_*
WH -> DB : Crée BI Warehouse Model
WH -> DB : Crée BI Fact Table
WH -> DB : Crée BI Dimension Table (*)

API -> SE : generate_definitions(dataset_doc, profiles)
SE -> DB : Crée BI KPI Definition (*)
SE -> DB : Crée BI Chart Definition (*)

API -> SE : generate_suggested_dashboard(dataset_doc, import_job)
SE -> DB : Crée BI Dashboard (type="System Suggested")
SE -> DB : Crée BI Dashboard Widget (*)

API -> DB : Met à jour BI Dataset (status="Ready", suggested_dashboard)
API -> DB : Met à jour BI Import Job (status="Success")

API --> FE : {route: "/desk/bi_studio/dashboard/{name}"}
FE --> U : Redirige vers le dashboard suggéré

@enduml
```

### 9.2 Génération d'un tableau de bord suggéré

```plantuml
@startuml
skinparam sequenceArrowThickness 2

participant "api/dataset.py\n(generate_suggested_dashboard)" as API
participant "services/suggestion_engine.py" as SE
database "MySQL\n(Frappe DB)" as DB

API -> SE : generate_definitions(dataset_doc, profiles)

alt Date + Numérique détectés
    SE -> DB : Crée KPI (SUM top 5 colonnes numériques)
    SE -> DB : Crée Chart (Line, évolution temporelle)
else Catégorie + Numérique détectés
    SE -> DB : Crée KPI (SUM top 5 colonnes numériques)
    SE -> DB : Crée Chart (Bar, top 10)
    SE -> DB : Crée Chart (Donut, si ≤ 8 valeurs distinctes)
else Numérique uniquement
    SE -> DB : Crée Chart (Histogram)
else 2 Numériques + Catégorie/Date
    SE -> DB : Crée Chart (Combined, double axe)
end

SE --> API : kpi_definitions[], chart_definitions[]

API -> SE : generate_suggested_dashboard(dataset_doc, import_job)
SE -> SE : unique_dashboard_name(base)
SE -> SE : default_layout(widgets)
SE -> DB : Crée BI Dashboard (type="System Suggested",\nwidgets_json, layout_json)
SE -> DB : Crée BI Dashboard Widget (*) pour chaque définition

SE --> API : dashboard_doc

API -> DB : Met à jour BI Dataset.suggested_dashboard

@enduml
```

### 9.3 Création d'un tableau de bord personnalisé

```plantuml
@startuml
skinparam sequenceArrowThickness 2

actor "Utilisateur" as U
participant "bi_studio.js\n(Frontend)" as FE
participant "api/dashboard.py\n(create_dashboard)" as API
participant "services/permissions.py" as PERM
database "MySQL\n(Frappe DB)" as DB

U -> FE : Navigue vers /dashboard-builder/new
FE -> FE : Charge la liste des datasets disponibles
U -> FE : Sélectionne un dataset, saisit nom + description
U -> FE : Configure et ajoute les widgets
U -> FE : Valide la création

FE -> API : POST create_dashboard(dataset_name, dashboard_name,\ndescription, widgets_json, filters_json, layout_json)

API -> PERM : ensure_authenticated()
PERM --> API : OK

API -> PERM : ensure_dataset_access(dataset_name)
PERM --> API : OK

API -> DB : Vérifie unicité du nom (dashboard_name)
API -> DB : Crée BI Dashboard (type="User Created",\nwidgets_json, filters_json, layout_json)
API -> DB : Crée BI Dashboard Widget (*) depuis widgets_json

API --> FE : {route: "/desk/bi_studio/dashboard/{name}"}
FE --> U : Redirige vers le dashboard créé

@enduml
```

### 9.4 Ajout d'un widget

```plantuml
@startuml
skinparam sequenceArrowThickness 2

actor "Utilisateur" as U
participant "bi_studio.js\n(Builder)" as FE
participant "api/dashboard.py\n(get_chart_data)" as API
participant "services/query.py" as QS
database "MySQL\n(bi_fact_*)" as DB

U -> FE : Sélectionne le type de widget
U -> FE : Configure colonne, calcul, type de graphique

FE -> API : GET get_chart_data(dataset_name, widget_json)
API -> QS : get_chart_data(dataset_doc, widget)
QS -> QS : calculation_sql(calculation_type, value_field)
QS -> QS : validate_column(dataset_doc, column_name)
QS -> DB : SELECT `category_field`, SUM(`value_field`)\nFROM bi_fact_*\nGROUP BY `category_field`\nORDER BY 2 DESC LIMIT top_n
DB --> QS : résultats
QS --> API : {labels: [...], values: [...]}
API --> FE : données de prévisualisation

FE -> FE : Rend le graphique (Chart.js)
U -> FE : Confirme l'ajout du widget
FE -> FE : Ajoute le widget à widgets_json en mémoire

U -> FE : Sauvegarde le dashboard
FE -> API : POST save_widget_config(dashboard_name, widgets_json)
API --> FE : OK

@enduml
```

### 9.5 Sauvegarde de la configuration d'un dashboard

```plantuml
@startuml
skinparam sequenceArrowThickness 2

actor "Utilisateur" as U
participant "bi_studio.js\n(Frontend)" as FE
participant "api/dashboard.py\n(update_dashboard)" as API
participant "services/permissions.py" as PERM
database "MySQL\n(Frappe DB)" as DB

U -> FE : Clique sur "Sauvegarder"
FE -> FE : Sérialise widgets_json, filters_json, layout_json

FE -> API : POST update_dashboard(dashboard_name, dashboard_title,\ndescription, widgets_json, filters_json, layout_json)

API -> PERM : ensure_dashboard_access(dashboard_name, write=True)
PERM --> API : OK

API -> DB : frappe.get_doc("BI Dashboard", dashboard_name)
API -> DB : Met à jour dashboard_name, description
API -> DB : Met à jour widgets_json, filters_json, layout_json
API -> DB : Synchronise la table enfant BI Dashboard Widget

API --> FE : {success: true}
FE --> U : Confirmation de sauvegarde

@enduml
```

### 9.6 Génération d'une analyse IA

```plantuml
@startuml
skinparam sequenceArrowThickness 2

actor "Utilisateur" as U
participant "bi_studio.js\n(Frontend)" as FE
participant "api/ai.py\n(analyze_dashboard)" as API
participant "services/cohere_service.py" as CS
participant "API Cohere\n(command-a-03-2025)" as COHERE
database "MySQL\n(Frappe DB)" as DB

U -> FE : Clique sur "Analyser le dashboard"
FE -> API : POST analyze_dashboard(dashboard_name)

API -> CS : analyze_dashboard_with_cohere(dashboard_name)
CS -> DB : Charge BI Dashboard + widgets_json
CS -> CS : build_dashboard_summary(dashboard)\n(calcule KPI + données graphiques)
CS -> CS : build_prompt(summary)\n(construit le prompt structuré)

CS -> COHERE : POST https://api.cohere.com/v2/chat\n{model, messages, temperature: 0.2}
note right of COHERE : Timeout: 60 secondes
COHERE --> CS : Réponse JSON (bloc de code)

CS -> CS : parse_response(response_text)\n(extrait le JSON de la réponse)

CS -> DB : Crée BI AI Analysis\n(summary_short, summary_detailed,\nkpi_interpretation, chart_interpretation,\ntrends, anomalies, recommendations,\nsuggested_kpis, suggested_charts,\nconclusion, confidence_level, response_json)

CS --> API : analysis_doc
API --> FE : {route: "/desk/bi_studio/ai-analysis/{name}"}
FE --> U : Redirige vers l'analyse générée

@enduml
```

### 9.7 Consultation du tableau de bord administrateur

```plantuml
@startuml
skinparam sequenceArrowThickness 2

actor "Administrateur" as A
participant "bi_studio.js\n(Frontend)" as FE
participant "api/admin.py\n(get_admin_dashboard_summary)" as API
participant "services/permissions.py" as PERM
database "MySQL\n(Frappe DB)" as DB

A -> FE : Navigue vers /desk/bi_studio/admin
FE -> API : GET get_admin_dashboard_summary()

API -> PERM : ensure_admin()

alt Utilisateur non administrateur
    PERM --> API : PermissionError
    API --> FE : Erreur 403
    FE --> A : Page "Accès refusé"
else Utilisateur administrateur
    PERM --> API : OK
    
    API -> DB : SELECT COUNT(*) FROM `tabBI Dataset`
    API -> DB : SELECT COUNT(*) FROM `tabBI Dashboard`
    API -> DB : SELECT COUNT(*) FROM `tabBI AI Analysis`
    API -> DB : SELECT COUNT(DISTINCT generated_by)\nFROM `tabBI AI Analysis`
    API -> DB : SELECT COUNT(*) FROM `tabBI Import Job`\nWHERE status="Success"
    
    DB --> API : statistiques globales
    
    API -> API : get_imports_over_time() — tendances temporelles
    
    API --> FE : {total_datasets, total_dashboards,\ntotal_ai_analyses, active_users,\nsuccessful_imports, imports_over_time}
    FE --> A : Affichage du tableau de bord admin
end

@enduml
```

---

## 10. Diagrammes d'activité

### 10.1 Importation d'un dataset

```plantuml
@startuml
skinparam activityFontStyle Bold
start

:Sélectionner un fichier;
:Appeler preview_dataset();

if (Extension valide ?) then (Non)
    :Afficher erreur de format;
    stop
else (Oui)
    :Afficher prévisualisation (20 lignes);
    :Saisir nom, description, tags;
    :Confirmer l'importation;

    :Appeler import_dataset();
    :Créer BI Import Job (status=Running);
    :Lire le fichier Excel (pandas);

    if (Nombre de lignes > 1000 ?) then (Oui)
        :Erreur : limite dépassée;
        :Mettre BI Import Job status=Failed;
        stop
    else (Non)
        :Nettoyer le DataFrame;
        :Profiler les colonnes (ColumnProfile);
        :Créer BI Dataset (status=Processing);
        :Créer BI Dataset Column (*);

        fork
            :Créer table bi_raw_*;
        fork again
            :Créer table bi_clean_*;
        fork again
            :Créer tables bi_dim_* (catégories & dates);
        fork again
            :Créer table bi_fact_*;
        end fork

        :Créer BI Warehouse Model;
        :Créer BI Fact Table;
        :Créer BI Dimension Table (*);

        :Générer les définitions KPI & Chart;
        :Générer le dashboard suggéré;

        :Mettre BI Dataset status=Ready;
        :Mettre BI Import Job status=Success;
        :Retourner la route du dashboard;
        stop
    endif
endif

@enduml
```

### 10.2 Génération automatique d'un dashboard

```plantuml
@startuml
skinparam activityFontStyle Bold
start

:Analyser les ColumnProfile du dataset;

if (Colonnes date ET numériques ?) then (Oui)
    :Créer KPI pour chaque colonne numérique (SUM);
    :Créer Line Chart (évolution temporelle);
else (Non)
    if (Colonnes catégorie ET numériques ?) then (Oui)
        :Créer KPI pour chaque colonne numérique (SUM);
        :Créer Bar Chart (top 10 catégories);
        if (Cardinalité ≤ 8 ?) then (Oui)
            :Créer Donut Chart;
        endif
    else (Non)
        if (Colonnes numériques uniquement ?) then (Oui)
            :Créer Histogram Chart;
        else (Non)
            if (2 Numériques + Catégorie/Date ?) then (Oui)
                :Créer Combined Chart (double axe);
            endif
        endif
    endif
endif

:Assembler les widgets;
:Générer le layout par défaut (5 KPI cards + grille);
:Générer un nom unique pour le dashboard;
:Créer BI Dashboard (type=System Suggested);
:Créer BI Dashboard Widget (*);
:Mettre à jour BI Dataset.suggested_dashboard;

stop
@enduml
```

### 10.3 Création d'un dashboard personnalisé

```plantuml
@startuml
skinparam activityFontStyle Bold
start

:Sélectionner un dataset source;
:Saisir nom et description;

repeat
    :Sélectionner le type de widget;
    :Configurer la colonne source;
    :Choisir la fonction de calcul;

    if (Widget de type Chart ?) then (Oui)
        :Sélectionner le type de graphique;
        :Choisir la colonne catégorie;
        :Définir le Top N;
        :Prévisualiser le graphique;
    else if (Widget de type KPI ?) then (Oui)
        :Choisir le format d'affichage;
    else if (Widget de type Table ?) then (Oui)
        :Configurer les colonnes affichées;
    endif

    :Ajouter le widget à la grille;
    :Positionner et redimensionner;

repeat while (Ajouter un autre widget ?) is (Oui)

:Appliquer des filtres globaux (optionnel);

:Confirmer la création;
:Appeler create_dashboard();
:Vérifier l'unicité du nom;
:Créer BI Dashboard (type=User Created);
:Créer BI Dashboard Widget (*);
:Rediriger vers le dashboard créé;

stop
@enduml
```

### 10.4 Configuration d'un widget

```plantuml
@startuml
skinparam activityFontStyle Bold
start

:Ouvrir le builder de dashboard;
:Cliquer sur "Ajouter un widget";

:Sélectionner le type de widget;

if (KPI Card ?) then (Oui)
    :Sélectionner la colonne source;
    :Sélectionner la fonction (Total/Moyenne/Min/Max/Nombre);
    :Choisir le format (Number/Currency/Percent);
    :Appeler get_kpi_value() pour prévisualiser;
else if (Chart ?) then (Oui)
    :Sélectionner le type de graphique;
    :Sélectionner la colonne valeur;
    :Sélectionner la colonne catégorie (si applicable);
    :Définir la fonction d'agrégation;
    :Définir le Top N (défaut: 10);
    :Appeler get_chart_data() pour prévisualiser;
    :Afficher via Chart.js;
else if (Table ?) then (Oui)
    :Sélectionner les colonnes à afficher;
    :Définir la pagination;
    :Appeler get_clean_rows() pour prévisualiser;
else (Text)
    :Saisir le contenu texte;
endif

:Confirmer la configuration;
:Ajouter le widget à widgets_json;
:Appeler save_widget_config();

stop
@enduml
```

### 10.5 Génération d'une analyse IA

```plantuml
@startuml
skinparam activityFontStyle Bold
start

:Déclencher l'analyse depuis l'interface;
:Appeler analyze_dashboard(dashboard_name);
:Vérifier l'authentification;

:Charger BI Dashboard (widgets_json);
:Appeler build_dashboard_summary();

fork
    :Calculer les valeurs KPI actuelles;
fork again
    :Calculer les données des graphiques;
end fork

:Assembler le résumé JSON du dashboard;
:Appeler build_prompt(summary);

:Lire COHERE_API_KEY depuis l'environnement;

if (Clé API absente ?) then (Oui)
    :Afficher erreur de configuration;
    stop
else (Non)
    :Appeler call_cohere(api_key, prompt)\nPOST api.cohere.com/v2/chat;

    if (Timeout (> 60 s) ou erreur API ?) then (Oui)
        :Afficher message d'erreur;
        stop
    else (Non)
        :Recevoir la réponse Cohere;
        :Appeler parse_response(response_text);

        if (JSON valide dans la réponse ?) then (Non)
            :Afficher erreur de parsing;
            stop
        else (Oui)
            :Créer BI AI Analysis;
            :Persister tous les champs générés;
            :Retourner la route de l'analyse;
            stop
        endif
    endif
endif

@enduml
```

---

## 11. Identification et sélection des indicateurs

Les indicateurs suivants ont été identifiés dans le code source de BI Studio, notamment dans les fichiers `config.py`, `services/query.py`, `services/suggestion_engine.py` et `api/admin.py`.

| ID | Indicateur | Principe | Méthode d'obtention |
|---|---|---|---|
| IND-01 | Nombre total de datasets | Comptage des enregistrements BI Dataset | `SELECT COUNT(*) FROM tabBI Dataset` (admin API) |
| IND-02 | Nombre total de dashboards | Comptage des enregistrements BI Dashboard | `SELECT COUNT(*) FROM tabBI Dashboard` (admin API) |
| IND-03 | Nombre total d'analyses IA | Comptage des enregistrements BI AI Analysis | `SELECT COUNT(*) FROM tabBI AI Analysis` (admin API) |
| IND-04 | Utilisateurs actifs en IA | Nombre d'utilisateurs distincts ayant généré des analyses | `SELECT COUNT(DISTINCT generated_by) FROM tabBI AI Analysis` |
| IND-05 | Importations réussies | Nombre de BI Import Job avec status="Success" | `SELECT COUNT(*) WHERE status="Success"` |
| IND-06 | Importations dans le temps | Évolution du nombre d'importations (par jour/mois) | `get_imports_over_time(group_by, date_from, date_to)` |
| IND-07 | Total (SUM) | Somme d'une colonne numérique | `SELECT SUM(value_field) FROM bi_fact_*` |
| IND-08 | Moyenne (AVG) | Valeur moyenne d'une colonne numérique | `SELECT AVG(value_field) FROM bi_fact_*` |
| IND-09 | Minimum (MIN) | Valeur minimale d'une colonne numérique | `SELECT MIN(value_field) FROM bi_fact_*` |
| IND-10 | Maximum (MAX) | Valeur maximale d'une colonne numérique | `SELECT MAX(value_field) FROM bi_fact_*` |
| IND-11 | Nombre d'occurrences (COUNT) | Comptage des enregistrements | `SELECT COUNT(value_field) FROM bi_fact_*` |
| IND-12 | Nombre de valeurs uniques (COUNT DISTINCT) | Cardinalité d'une colonne | `SELECT COUNT(DISTINCT value_field) FROM bi_fact_*` |
| IND-13 | Nombre de lignes du dataset | Cardinalité totale du dataset importé | Champ `row_count` de BI Dataset |
| IND-14 | Nombre de colonnes du dataset | Nombre de dimensions du dataset | Champ `column_count` de BI Dataset |
| IND-15 | KPI personnalisé (format Number) | Indicateur numérique brut | Calcul SQL + format_type = "Number" |
| IND-16 | KPI personnalisé (format Currency) | Indicateur monétaire | Calcul SQL + format_type = "Currency" |
| IND-17 | KPI personnalisé (format Percent) | Indicateur en pourcentage | Calcul SQL + format_type = "Percent" |
| IND-18 | Niveau de confiance IA | Évaluation de la qualité de l'analyse Cohere | Champ `confidence_level` : Haut \| Moyen \| Bas |

**Indicateurs mentionnés dans le besoin mais non présents dans le code source :**
- Taux d'exploitation des datasets : non implémenté
- Tendance temporelle comme visualisation automatique distincte : partiellement couvert par le Line chart du moteur de suggestion
- Variation positive ou négative (delta) : non implémenté

---

## 12. Synthèse de conception

BI Studio est une application de Business Intelligence bien structurée, intégrée nativement dans l'écosystème Frappe/ERPNext. Son architecture repose sur une séparation claire des responsabilités entre les couches de données, de logique métier, d'exposition API et de présentation.

### Rôle des datasets

Les datasets constituent l'entité centrale de BI Studio. Chaque dataset représente un fichier Excel importé, enrichi par un pipeline ETL automatisé qui nettoie, type et persiste les données dans un mini-entrepôt analytique en étoile (tables de faits et de dimensions). Les métadonnées structurées (BI Dataset Column) permettent au système de comprendre la nature de chaque colonne et d'adapter automatiquement les visualisations proposées.

### Rôle des dashboards

Les dashboards offrent deux modes complémentaires. Le mode "System Suggested" génère automatiquement un tableau de bord après chaque importation, en appliquant des règles prédéfinies basées sur les types de colonnes détectés. Le mode "User Created" laisse l'utilisateur construire librement son tableau de bord à l'aide du builder visuel. Dans les deux cas, la configuration (widgets, layout, filtres) est persistée sous forme de JSON dans le DocType BI Dashboard, garantissant la reproductibilité des vues.

### Rôle des widgets

Les widgets sont les unités de visualisation du dashboard. Ils se déclinent en quatre types (KPI Card, Chart, Table, Text) et encapsulent chacun une configuration autonome (colonne source, calcul, filtres). Leur rendu est calculé à la volée par le service de requête (`query.py`), qui exécute des agrégations SQL paramétrées et sécurisées sur la table de faits correspondante.

### Rôle des KPI et visualisations

Les KPI offrent une vue synthétique des métriques clés via six fonctions d'agrégation (SUM, AVG, MIN, MAX, COUNT, COUNT DISTINCT). Les visualisations graphiques (Bar, Line, Pie, Donut, Histogram, Gauge, Combined) enrichissent l'analyse en exposant les distributions, tendances et proportions des données. Le rendu s'appuie sur la bibliothèque Chart.js côté client.

### Rôle des services, contrôleurs et API

La logique métier est entièrement centralisée dans le répertoire `services/`. Chaque service couvre une responsabilité précise : ETL (`etl.py`), entrepôt de données (`warehouse.py`), génération de suggestions (`suggestion_engine.py`), exécution des requêtes analytiques (`query.py`), intégration Cohere (`cohere_service.py`), export (`export.py`), contrôle d'accès (`permissions.py`), sérialisation JSON (`serialization.py`) et nommage SQL (`naming.py`). Les contrôleurs API (`api/`) exposent ces services sous forme d'endpoints REST Frappe, sans contenir de logique métier propre.

### Rôle de l'intelligence artificielle

L'intégration IA repose sur l'API externe Cohere. Le service `cohere_service.py` collecte les données du dashboard, construit un prompt structuré et envoie une requête au modèle `command-a-03-2025`. La réponse JSON est parsée et persistée dans le DocType BI AI Analysis, qui constitue un rapport analytique complet incluant résumé, interprétations, tendances, anomalies, recommandations et niveau de confiance. La clé API n'est jamais exposée au frontend.

### Rôle du tableau de bord administrateur

Le module d'administration (`api/admin.py`) offre aux utilisateurs disposant du rôle Administrator ou System Manager une vue transversale de l'activité globale de la plateforme : comptages, historique des importations, listes complètes des entités et actions de suppression. L'accès est systématiquement contrôlé par `ensure_admin()`.

### Persistance des données

Les données sont persistées à deux niveaux. Le niveau métadonnées utilise le système de DocTypes Frappe (MySQL/InnoDB), qui stocke les configurations, statuts et relations entre entités. Le niveau données analytiques utilise des tables SQL dédiées créées dynamiquement par `warehouse.py` (tables `bi_raw_*`, `bi_clean_*`, `bi_fact_*`, `bi_dim_*`), dont les noms sont générés de façon déterministe via un token SHA1 pour garantir l'unicité et la cohérence. La suppression d'un dataset déclenche une cascade complète : suppression des dashboards liés, des analyses IA, des favoris et des tables SQL analytiques.

### Cohérence interface utilisateur / données stockées

L'interface SPA (`bi_studio.js`) maintient un état local de la configuration du dashboard (widgets, layout, filtres) qui est synchronisé avec la base de données à chaque opération de sauvegarde. Les champs JSON (`widgets_json`, `filters_json`, `layout_json`) jouent le rôle de pont entre la représentation visuelle et la persistance structurée. Les calculs des indicateurs sont toujours effectués en temps réel côté serveur, garantissant la cohérence avec l'état actuel des tables analytiques.

---

*Document généré à partir de l'analyse du code source du projet BI Studio (version 0.1.0).*  
*Chemin du projet : `/home/dell/frappe-bench/apps/bi_studio/`*
