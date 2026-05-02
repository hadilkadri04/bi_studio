# Documentation ETL & Data Warehouse — BI Studio

> **Projet :** BI Studio — Application d'analyse décisionnelle intégrée à Frappe/ERPNext  
> **Version :** 0.1.0 · Python 3.10+ · Frappe 15+ · ERPNext 15+  
> **Base de données :** MariaDB (InnoDB)  
> **Date de génération :** 2026-05-02  

---

## Table des matières

1. [Vue d'ensemble de l'architecture](#1-vue-densemble-de-larchitecture)
2. [Flux global du pipeline ETL](#2-flux-global-du-pipeline-etl)
3. [Étape E — Extraction](#3-étape-e--extraction)
4. [Étape T — Transformation](#4-étape-t--transformation)
5. [Étape L — Chargement dans le Warehouse](#5-étape-l--chargement-dans-le-warehouse)
6. [Architecture du Data Warehouse (Star Schema)](#6-architecture-du-data-warehouse-star-schema)
7. [Couche Requêtage & Analytics](#7-couche-requêtage--analytics)
8. [Moteur de suggestions BI](#8-moteur-de-suggestions-bi)
9. [Couche API & Orchestration](#9-couche-api--orchestration)
10. [Catalogue des DocTypes Frappe](#10-catalogue-des-doctypes-frappe)
11. [Services techniques transverses](#11-services-techniques-transverses)
12. [Conventions de nommage SQL](#12-conventions-de-nommage-sql)
13. [Configuration & paramètres](#13-configuration--paramètres)
14. [Matrice des fichiers sources](#14-matrice-des-fichiers-sources)

---

## 1. Vue d'ensemble de l'architecture

BI Studio est une application Frappe qui implémente un pipeline ETL complet depuis l'ingestion d'un fichier Excel jusqu'à la visualisation dans un tableau de bord décisionnel. L'ensemble du traitement est effectué côté serveur en Python, avec persistance dans MariaDB.

```
┌──────────────────────────────────────────────────────────────────────┐
│                          BI STUDIO — Couches                         │
├────────────┬──────────────┬───────────────────┬──────────────────────┤
│  INGESTION │  ETL ENGINE  │  DATA WAREHOUSE   │  ANALYTICS LAYER     │
│            │              │                   │                      │
│  Fichier   │  Extract     │  bi_raw_*         │  KPI Definitions     │
│  Excel     │  Transform   │  bi_clean_*       │  Chart Definitions   │
│  (.xlsx /  │  Profiling   │  bi_dim_*  (N)    │  Suggestion Engine   │
│   .xls)    │  Cleaning    │  bi_fact_*        │  Dashboards          │
│            │              │                   │  AI Analysis         │
└────────────┴──────────────┴───────────────────┴──────────────────────┘
```

### Composants principaux

| Couche | Fichier(s) source | Rôle |
|--------|-------------------|------|
| Extraction | `services/etl.py` | Lecture, validation, nettoyage |
| Warehouse | `services/warehouse.py` | Création des tables SQL |
| Nommage | `services/naming.py` | Identifiants SQL sécurisés |
| Requêtage | `services/query.py` | Agrégations et exports |
| Suggestions | `services/suggestion_engine.py` | KPIs et graphiques automatiques |
| Orchestration | `api/dataset.py` | Endpoint REST principal |
| Export | `services/export.py` | Export XLSX / PNG |
| Sécurité | `services/permissions.py` | Contrôle d'accès |
| Nettoyage | `services/cleanup.py` | Suppression en cascade |

---

## 2. Flux global du pipeline ETL

Le pipeline est déclenché par l'appel API `import_dataset()` et s'exécute en séquence synchrone.

```
Utilisateur
    │
    │  POST /api/method/bi_studio.api.dataset.import_dataset
    │  { file_url, dataset_name, description, tags }
    ▼
┌─────────────────────────────────────────────────────────────────────┐
│  api/dataset.py :: import_dataset()                                 │
│                                                                     │
│  ① resolve_file()          → Validation fichier Frappe             │
│  ② create_import_job()     → Traçabilité (BI Import Job)           │
│  ③ read_excel_file()       → Lecture pandas DataFrame               │
│  ④ clean_dataframe()       → Nettoyage + profiling colonnes         │
│  ⑤ build_dataset_columns() → Métadonnées colonnes (BI Dataset)     │
│  ⑥ create_analytical_tables() → Création warehouse SQL             │
│  ⑦ generate_definitions()  → KPIs et graphiques auto               │
│  ⑧ generate_suggested_dashboard() → Dashboard initial              │
│  ⑨ Mise à jour statut → "Ready"                                    │
└─────────────────────────────────────────────────────────────────────┘
    │
    ▼
  Réponse : { dataset, suggested_dashboard, route }
```

---

## 3. Étape E — Extraction

**Fichier :** `bi_studio/services/etl.py`

### 3.1 Validation de l'extension

```python
# etl.py :: validate_extension(file_name)
```

Vérifie que l'extension du fichier appartient à la liste autorisée. Lance une exception Frappe si le format est invalide.

| Paramètre | Valeur |
|-----------|--------|
| Extensions autorisées | `.xlsx`, `.xls` |
| Source de config | `config.ALLOWED_IMPORT_EXTENSIONS` |
| Exception | `frappe.throw()` — message localisé |

### 3.2 Résolution du fichier Frappe

```python
# etl.py :: resolve_file(file_url=None, file_name=None)
```

Récupère le document `File` de Frappe par `file_url` ou `file_name`. Retourne le document et le chemin absolu sur disque.

**Logique :**
1. Construction du filtre (`name` ou `file_url`)
2. Requête `frappe.db.get_value("File", ...)` 
3. Récupération de `file_doc.get_full_path()`
4. Re-validation de l'extension sur le nom réel du fichier

### 3.3 Lecture du fichier Excel

```python
# etl.py :: read_excel_file(path)
```

Charge le fichier via `pandas.read_excel(path, dtype=object)`. Le paramètre `dtype=object` force la lecture de toutes les valeurs en chaîne brute afin de ne pas perdre d'information lors du profiling de type.

**Contrôles :**
- Nombre de lignes ≤ `MAX_IMPORT_ROWS` (1 000)
- Présence d'au moins une colonne

### 3.4 Prévisualisation (mode aperçu)

```python
# etl.py :: preview_excel(file_url=None, file_name=None)
```

Exécute les étapes d'extraction et de nettoyage sans écriture en base. Retourne :

```json
{
  "file": "File-xxxx",
  "file_url": "/files/data.xlsx",
  "file_name": "data.xlsx",
  "total_rows": 342,
  "total_columns": 8,
  "columns": [ { "label": "Montant", "name": "montant", "data_type": "Number", ... } ],
  "preview": [ [...row1...], [...row2...] ]
}
```

---

## 4. Étape T — Transformation

**Fichier :** `bi_studio/services/etl.py` — fonction `clean_dataframe()`

La transformation produit deux artefacts :
- Un **DataFrame nettoyé** (`clean_df`)
- Une liste de **profils de colonnes** (`List[ColumnProfile]`)

### 4.1 Nettoyage des noms de colonnes

```python
df.columns = dedupe_names(df.columns)
```

Délègue à `naming.dedupe_names()` pour produire des identifiants SQL valides, uniques et sans caractères spéciaux (voir §12).

### 4.2 Normalisation des valeurs texte

Pour chaque colonne de type `object` (chaîne) :
1. Suppression des espaces en début/fin (`str.strip()`)
2. Remplacement des valeurs vides et équivalents NULL (`""`, `"nan"`, `"NaN"`, `"NULL"`, `"null"`) par `None`

### 4.3 Déduplication

```python
df = df.drop_duplicates().reset_index(drop=True)
```

Suppression des lignes dupliquées exactes. L'index est réinitialisé.

### 4.4 Détection automatique du type de données

Pour chaque colonne, deux conversions pandas sont tentées en parallèle :

```
converted_numeric = pd.to_numeric(series, errors="coerce")
converted_date   = pd.to_datetime(series, errors="coerce")
```

**Règles de décision (par ordre de priorité) :**

| Condition | Type assigné | Colonne convertie |
|-----------|-------------|-------------------|
| `numeric_ratio ≥ 0.70` (70 % des non-nuls convertibles en nombre) | `Number` | `pd.to_numeric` |
| `date_ratio ≥ 0.60` (60 % des non-nuls convertibles en date) | `Date` | `pd.to_datetime(...).dt.date` |
| Sinon | `Text` | `str()` ou `None` |

### 4.5 Construction du profil de colonne (`ColumnProfile`)

```python
@dataclass
class ColumnProfile:
    label: str          # Libellé original de l'en-tête Excel
    name: str           # Identifiant SQL dérivé (snake_case)
    data_type: str      # "Number" | "Date" | "Text"
    is_numeric: bool
    is_category: bool
    is_date: bool
    distinct_count: int
    null_count: int
    sample_values: list  # 5 premières valeurs non-nulles
```

**Détermination de `is_category` :**

Une colonne est catégorielle si :
- Elle est de type `Text` (non numérique, non date) **ET** son nombre de valeurs distinctes ≤ `min(100, max(20, n_lignes / 2))`
- **OU** elle est de type `Date` (toujours considérée comme catégorielle pour le regroupement)

---

## 5. Étape L — Chargement dans le Warehouse

**Fichier :** `bi_studio/services/warehouse.py`

### 5.1 Orchestrateur principal

```python
# warehouse.py :: create_analytical_tables(dataset_doc, raw_df, clean_df, profiles)
```

Crée l'ensemble des tables SQL du warehouse pour un dataset. Retourne le dictionnaire `model` décrivant le schéma complet.

**Séquence d'exécution :**

```
1. Générer les noms de tables (naming.table_name)
2. DROP TABLE IF EXISTS (raw, clean, fact)
3. Créer et remplir bi_raw_*    ← données brutes
4. Créer et remplir bi_clean_*  ← données nettoyées et typées
5. create_dimension_tables()     ← tables de dimensions
6. create_fact_table()           ← table de faits (star schema)
7. sync_warehouse_docs()         ← métadonnées DocTypes Frappe
```

### 5.2 Table RAW (`bi_raw_*`)

```sql
CREATE TABLE `bi_raw_<token>` (
    `id`           INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `col1`         LONGTEXT,
    `col2`         LONGTEXT,
    -- toutes les colonnes en LONGTEXT
) ENGINE=InnoDB;
```

- Copie fidèle des données sources
- Toutes les colonnes sont `LONGTEXT` (pas de conversion)
- Sert de source de vérité et d'audit

### 5.3 Table CLEAN (`bi_clean_*`)

```sql
CREATE TABLE `bi_clean_<token>` (
    `id`           INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `montant`      DOUBLE,    -- Number → DOUBLE
    `date_vente`   DATE,      -- Date   → DATE
    `categorie`    LONGTEXT,  -- Text   → LONGTEXT
) ENGINE=InnoDB;
```

**Mapping de types SQL :**

| Type ETL | Type SQL MariaDB |
|----------|-----------------|
| `Number` | `DOUBLE` |
| `Date` | `DATE` |
| `Text` | `LONGTEXT` |

### 5.4 Insertion par lots (`_bulk_insert`)

```python
# warehouse.py :: _bulk_insert(table, columns, rows)
```

Les données sont insérées par tranches de **200 lignes** pour optimiser les performances et éviter les dépassements de taille de requête SQL.

```sql
INSERT INTO `bi_clean_xxx` (`col1`, `col2`) VALUES (%s, %s), (%s, %s), ... -- 200 lignes max
```

### 5.5 Normalisation des valeurs (`_normalise_value`)

Avant insertion, chaque valeur est normalisée :
- `None` → `NULL`
- `float('nan')` → `NULL`  
- `datetime.datetime` → `datetime.date` (extraction de la partie date)

---

## 6. Architecture du Data Warehouse (Star Schema)

### 6.1 Vue d'ensemble du schéma

```
                    ┌──────────────────────┐
                    │   bi_dim_date_*      │
                    │  ─────────────────── │
                    │  id   INT PK         │
                    │  value DATE          │
                    │  year  INT           │
                    │  month INT           │
                    │  day   INT           │
                    └──────────┬───────────┘
                               │ FK: date_vente_id
                               │
┌──────────────────┐    ┌──────▼──────────────────────────────┐
│  bi_dim_cat_*    │    │         bi_fact_<token>              │
│ ──────────────── │    │  ─────────────────────────────────── │
│ id   INT PK      ◄────┤  id            INT PK AUTO_INCREMENT │
│ value VARCHAR(255│    │  source_row_id INT  (→ bi_clean id)  │
└──────────────────┘    │  montant       DOUBLE                │
  FK: categorie_id      │  quantite      DOUBLE                │
                        │  date_vente_id INT  (→ bi_dim_date)  │
                        │  categorie_id  INT  (→ bi_dim_cat)   │
                        └──────────────────────────────────────┘
```

### 6.2 Tables de dimensions (`bi_dim_*`)

**Fichier :** `warehouse.py :: create_dimension_tables()`

Une table de dimension est créée pour chaque colonne dont `is_category = True` ou `is_date = True`.

#### Dimension Date

```sql
CREATE TABLE `bi_dim_<col>_<token>` (
    `id`    INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `value` DATE,
    `year`  INT,
    `month` INT,
    `day`   INT
) ENGINE=InnoDB;
```

Peuplée avec les **valeurs uniques triées** de la colonne source. Les attributs temporels (`year`, `month`, `day`) sont extraits en Python lors du chargement.

#### Dimension Catégorie

```sql
CREATE TABLE `bi_dim_<col>_<token>` (
    `id`    INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `value` VARCHAR(255)
) ENGINE=InnoDB;
```

Peuplée avec les **valeurs distinctes triées** de la colonne source (tronquées à 255 caractères).

### 6.3 Table de faits (`bi_fact_*`)

**Fichier :** `warehouse.py :: create_fact_table()`

La table de faits implémente un **schéma en étoile dénormalisé** :

```sql
CREATE TABLE `bi_fact_<token>` (
    `id`              INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    `source_row_id`   INT,          -- référence vers bi_clean.id
    `montant`         DOUBLE,       -- mesures numériques directes
    `quantite`        DOUBLE,
    `date_vente_id`   INT,          -- clé étrangère vers bi_dim_date_vente_*
    `categorie_id`    INT           -- clé étrangère vers bi_dim_categorie_*
) ENGINE=InnoDB;
```

**Règles de construction des champs :**
- Colonnes `is_numeric` → champ `DOUBLE` direct (mesure)
- Colonnes `is_category` ou `is_date` → champ `{col_name}_id INT` (clé étrangère)
- `source_row_id` → liaison vers la ligne correspondante dans `bi_clean_*`

**Résolution des clés étrangères :** Un dictionnaire de correspondance `{ str(valeur): id_dimension }` est chargé en mémoire depuis chaque table de dimension avant l'insertion des faits.

### 6.4 Métadonnées du modèle warehouse (`sync_warehouse_docs`)

**Fichier :** `warehouse.py :: sync_warehouse_docs()`

Après création des tables SQL, trois DocTypes Frappe sont créés/mis à jour pour stocker les métadonnées :

| DocType créé | Contenu |
|---|---|
| `BI Warehouse Model` | Noms des 3 tables + JSON complet du modèle |
| `BI Fact Table` | Nom de la table, nb lignes, listes colonnes numériques/date/catégorie |
| `BI Dimension Table` | Une entrée par dimension (nom table, type, colonne source, nb lignes) |

---

## 7. Couche Requêtage & Analytics

**Fichier :** `bi_studio/services/query.py`

### 7.1 Métadonnées des colonnes

```python
# query.py :: get_dataset_columns(dataset_name)
```

Retourne les colonnes depuis le DocType `BI Dataset Column` (enregistrement Frappe), triées par `display_order`. Les `sample_values_json` sont désérialisés à la volée.

### 7.2 Calcul des KPIs

```python
# query.py :: get_kpi_value(dataset_doc, widget)
```

Exécute une requête d'agrégation sur `bi_clean_*` :

```sql
SELECT SUM(`montant`) AS value FROM `bi_clean_<token>`
```

**Agrégations supportées :**

| Label UI | Fonction SQL |
|----------|-------------|
| Total | `SUM(col)` |
| Moyenne | `AVG(col)` |
| Minimum | `MIN(col)` |
| Maximum | `MAX(col)` |
| Nombre | `COUNT(*)` |
| Nombre unique | `COUNT(DISTINCT col)` |

### 7.3 Données de graphiques

```python
# query.py :: get_chart_data(dataset_doc, widget)
```

Génère les données selon le type de graphique :

**Graphiques agrégés (Bar, Line, Pie, Donut, Combined) :**
```sql
SELECT `category_field` AS label, SUM(`value_field`) AS value
FROM `bi_clean_<token>`
WHERE `category_field` IS NOT NULL
GROUP BY `category_field`
ORDER BY value DESC          -- ou ASC pour les dates
LIMIT 10
```

**Histogramme :**  
Calcul en Python : récupération de toutes les valeurs numériques, puis découpage en `N = min(10, max(4, √n))` intervalles égaux.

### 7.4 Données paginées (vue tableau)

```python
# query.py :: get_clean_rows(dataset_doc, start, page_length, search, order_by, order_dir)
```

```sql
SELECT `col1`, `col2`, ...
FROM `bi_clean_<token>`
WHERE CAST(`col1` AS CHAR) LIKE '%recherche%' OR ...
ORDER BY `col1` ASC
LIMIT 50 OFFSET 0
```

Retourne `{ columns, rows, total }` avec compte total pour la pagination.

---

## 8. Moteur de suggestions BI

**Fichier :** `bi_studio/services/suggestion_engine.py`

Le moteur analyse les profils de colonnes et génère automatiquement KPIs, graphiques et un dashboard initial sans intervention de l'utilisateur.

### 8.1 Génération des KPIs

```python
# suggestion_engine.py :: generate_definitions(dataset_doc, profiles)
```

Pour les **5 premières colonnes numériques**, crée un `BI KPI Definition` de type `Total (SUM)` :

```
Exemple : colonne "montant" → KPI "Total montant" = SUM(montant)
```

### 8.2 Génération automatique des graphiques

**Graphiques générés selon les données disponibles :**

| Condition | Type de graphique | Description |
|-----------|------------------|-------------|
| date + numérique | Line | Évolution de `numeric[0]` par date |
| catégorie + numérique | Bar | Top N `category[0]` par `numeric[0]` |
| catégorie ≤ 8 valeurs + numérique | Donut | Répartition par catégorie |
| colonne numérique présente | Histogram | Distribution de `numeric[0]` |
| ≥ 2 numériques + (date ou catégorie) | Combined | Comparaison bi-axe |

### 8.3 Génération du dashboard suggéré

```python
# suggestion_engine.py :: generate_suggested_dashboard(dataset_doc, import_job)
```

Assemble les KPIs et graphiques générés dans un `BI Dashboard` de type `System Suggested` :
- **Layout KPIs** : jusqu'à 5 cartes KPI en ligne
- **Grille graphiques** : chaque graphique en largeur 6/12, hauteur 4 unités
- Rattachement au `BI Import Job` source
- Mise à jour de `dataset_doc.suggested_dashboard`

---

## 9. Couche API & Orchestration

**Fichier :** `bi_studio/api/dataset.py`

### 9.1 Endpoint principal : `import_dataset`

```python
@frappe.whitelist()
def import_dataset(file_url, file_name, dataset_name, description, tags)
```

Chef d'orchestre du pipeline complet. Gestion d'erreurs : en cas d'exception, le `BI Import Job` passe en statut `Failed` et le dataset en `Failed`.

**Statuts du job d'import (`BI Import Job`) :**

```
Running  →  Success
         └→ Failed
```

**Statuts du dataset (`BI Dataset`) :**

```
Processing  →  Ready
            └→ Failed
```

### 9.2 Autres endpoints REST

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `preview_dataset` | GET | Aperçu sans import |
| `get_datasets` | GET | Liste des datasets (filtres, recherche) |
| `get_dataset_detail` | GET | Détail + données + KPIs + graphiques |
| `rename_dataset` | PUT | Renommer et modifier description/tags |
| `export_clean_dataset` | GET | Export XLSX des données nettoyées |
| `delete_dataset` | DELETE | Suppression en cascade |
| `get_dataset_kpis` | GET | KPIs avec valeurs calculées |
| `get_dataset_charts` | GET | Graphiques avec données agrégées |
| `get_suggested_dashboard` | GET | Dashboard suggéré |

### 9.3 Export de données

**Fichier :** `bi_studio/services/export.py`

```python
# export.py :: export_clean_dataset_file(dataset_name)
```

Exporte la `bi_clean_*` en fichier `.xlsx` via `pandas.ExcelWriter` + `openpyxl`. Le fichier est sauvegardé comme `File` Frappe (privé) et l'URL de téléchargement est retournée.

```python
# export.py :: save_dashboard_png(dashboard_name, image_data)
```

Accepte une image PNG encodée en base64 (générée côté navigateur) et la sauvegarde comme `File` Frappe.

---

## 10. Catalogue des DocTypes Frappe

Les DocTypes constituent la couche de **métadonnées persistantes** du warehouse. Les données analytiques réelles sont dans des tables SQL nues (hors ORM Frappe).

### 10.1 Couche Ingestion

#### `BI Dataset`

DocType principal. Référence centrale de tout le pipeline.

| Champ | Type | Description |
|-------|------|-------------|
| `dataset_name` | Data | Nom métier du dataset |
| `status` | Select | `Draft` / `Processing` / `Ready` / `Failed` |
| `source_file` | Data | URL Frappe du fichier source |
| `row_count` | Int | Nombre de lignes après nettoyage |
| `column_count` | Int | Nombre de colonnes |
| `imported_at` | Datetime | Horodatage d'import |
| `raw_table` | Data | Nom table `bi_raw_*` |
| `clean_table` | Data | Nom table `bi_clean_*` |
| `fact_table` | Data | Nom table `bi_fact_*` |
| `warehouse_model_json` | JSON | Schéma complet du modèle warehouse |
| `suggested_dashboard` | Link | Lien vers `BI Dashboard` suggéré |
| `import_job` | Link | Lien vers `BI Import Job` |
| `columns` | Table | Enfants `BI Dataset Column` |

#### `BI Dataset Column`

Table enfant de `BI Dataset`. Un enregistrement par colonne.

| Champ | Type | Description |
|-------|------|-------------|
| `column_label` | Data | Libellé original (en-tête Excel) |
| `column_name` | Data | Identifiant SQL (snake_case) |
| `data_type` | Select | `Number` / `Date` / `Text` |
| `is_numeric` | Check | Colonne numérique |
| `is_category` | Check | Colonne catégorielle |
| `is_date` | Check | Colonne date |
| `distinct_count` | Int | Nombre de valeurs distinctes |
| `null_count` | Int | Nombre de valeurs nulles |
| `sample_values_json` | JSON | 5 exemples de valeurs |
| `display_order` | Int | Ordre d'affichage |

#### `BI Import Job`

Traçabilité de chaque import. Permet l'audit et le diagnostic d'erreurs.

| Champ | Type | Description |
|-------|------|-------------|
| `source_file` | Data | URL du fichier importé |
| `imported_by` | Link | Utilisateur déclencheur |
| `status` | Select | `Running` / `Success` / `Failed` |
| `started_at` | Datetime | Début du traitement |
| `finished_at` | Datetime | Fin du traitement |
| `error_message` | Text | Message d'erreur (500 char max) |
| `row_count` | Int | Lignes importées |
| `column_count` | Int | Colonnes importées |
| `dataset` | Link | Dataset créé |

### 10.2 Couche Warehouse (Métadonnées)

#### `BI Warehouse Model`

Snapshot du schéma complet du warehouse pour un dataset.

| Champ | Description |
|-------|-------------|
| `dataset` | Lien vers `BI Dataset` |
| `raw_table` | Nom de la table brute |
| `clean_table` | Nom de la table nettoyée |
| `fact_table` | Nom de la table de faits |
| `model_json` | JSON complet : tables, dimensions, colonnes |
| `generated_at` | Horodatage de création |

#### `BI Fact Table`

Métadonnées de la table de faits.

| Champ | Description |
|-------|-------------|
| `table_name` | Nom SQL de la table |
| `row_count` | Nombre de lignes |
| `numeric_columns_json` | Liste JSON des colonnes numériques |
| `date_columns_json` | Liste JSON des colonnes date |
| `category_columns_json` | Liste JSON des colonnes catégorie |

#### `BI Dimension Table`

Une entrée par table de dimension créée.

| Champ | Description |
|-------|-------------|
| `table_name` | Nom SQL de la table dimension |
| `dimension_type` | `Category` ou `Date` |
| `source_column` | Nom de la colonne source |
| `row_count` | Nombre de valeurs distinctes |

### 10.3 Couche Analytics

#### `BI KPI Definition`

Définition d'un indicateur clé de performance.

| Champ | Description |
|-------|-------------|
| `dataset` | Dataset source |
| `label` | Titre du KPI |
| `source_column` | Colonne agrégée |
| `calculation_type` | `Total` / `Moyenne` / `Minimum` / `Maximum` / `Nombre` / `Nombre unique` |
| `format_type` | Format d'affichage |
| `value_json` | Valeur précalculée (cache) |
| `display_order` | Ordre d'affichage |

#### `BI Chart Definition`

Définition d'un graphique analytique.

| Champ | Description |
|-------|-------------|
| `title` | Titre du graphique |
| `chart_type` | `Bar` / `Line` / `Pie` / `Donut` / `Histogram` / `Gauge` / `Combined` / `Table` / `KPI Card` |
| `category_field` | Colonne de regroupement (axe X) |
| `value_field` | Colonne mesure primaire (axe Y) |
| `secondary_value_field` | Colonne mesure secondaire (graphique Combined) |
| `calculation_type` | Agrégation appliquée |
| `top_n` | Limite du nombre de catégories (défaut : 10) |
| `config_json` | Configuration complète |
| `data_preview_json` | Données précalculées (cache) |

### 10.4 Couche Tableau de bord

#### `BI Dashboard`

Conteneur de tableau de bord.

| Champ | Description |
|-------|-------------|
| `dashboard_name` | Nom du tableau de bord |
| `dataset` | Dataset rattaché |
| `dashboard_type` | `System Suggested` / `User Created` |
| `is_system_suggested` | Flag généré automatiquement |
| `widgets_json` | Configuration des widgets |
| `layout_json` | Disposition de la grille |
| `filters_json` | Filtres actifs |

#### `BI Dashboard Widget`

Table enfant de `BI Dashboard`. Un widget par ligne.

| Champ | Description |
|-------|-------------|
| `widget_type` | `KPI` ou `Chart` |
| `widget_name` | Titre affiché |
| `chart_type` | Type de graphique |
| `value_field` | Champ mesure |
| `category_field` | Champ catégorie |
| `calculation_type` | Agrégation |
| `display_order` | Ordre d'affichage |
| `visible` | Visibilité |
| `options_json` | Options complètes du widget |

### 10.5 Couche IA & UX

#### `BI AI Analysis`

Analyse textuelle générée via l'API Cohere.

| Champ | Description |
|-------|-------------|
| `dataset` | Dataset analysé |
| `dashboard` | Dashboard associé |
| `analysis_text` | Texte d'analyse IA |
| `analysis_type` | Type d'analyse |
| `confidence_score` | Score de confiance |
| `generated_at` | Horodatage |

#### `BI Favorite`

Favoris utilisateur pour datasets et dashboards.

| Champ | Description |
|-------|-------------|
| `user` | Utilisateur Frappe |
| `reference_doctype` | `BI Dataset` ou `BI Dashboard` |
| `reference_name` | Identifiant de l'objet |
| `created_at` | Horodatage |

---

## 11. Services techniques transverses

### 11.1 Permissions (`services/permissions.py`)

Contrôle d'accès à deux niveaux :

| Fonction | Rôle |
|----------|------|
| `ensure_authenticated()` | Vérifie qu'un utilisateur est connecté |
| `ensure_admin()` | Réservé aux administrateurs BI |
| `is_admin()` | Retourne `True` si l'utilisateur est admin |
| `ensure_dataset_access(name, write=False)` | Vérifie l'accès lecture/écriture au dataset |
| `ensure_dashboard_access(name, write=False)` | Vérifie l'accès lecture/écriture au dashboard |

Les utilisateurs standards n'ont accès qu'à leurs propres datasets (filtre `owner = session.user`). Les administrateurs voient tous les datasets.

### 11.2 Nettoyage en cascade (`services/cleanup.py`)

```python
# cleanup.py :: delete_dataset_cascade(dataset_name)
```

Suppression ordonnée :
1. Tables SQL du warehouse (`drop_dataset_tables`)
2. DocTypes liés : `BI Warehouse Model`, `BI Fact Table`, `BI Dimension Table`
3. KPIs et graphiques (`BI KPI Definition`, `BI Chart Definition`)
4. Dashboards associés (`BI Dashboard` + ses widgets enfants)
5. Analyses IA (`BI AI Analysis`)
6. Favoris (`BI Favorite`)
7. Document `BI Dataset` principal

### 11.3 Sérialisation (`services/serialization.py`)

| Fonction | Description |
|----------|-------------|
| `to_json(obj)` | Sérialise en JSON (dates ISO, NaN → null) |
| `from_json(s, default)` | Désérialise JSON avec valeur par défaut |
| `dataframe_preview(df)` | Retourne les 20 premières lignes sous forme de liste de dicts |

---

## 12. Conventions de nommage SQL

**Fichier :** `bi_studio/services/naming.py`

### 12.1 Transformation des libellés (`scrub_label`)

```
"Montant Total (€)"  →  "montant_total"
"Date de vente"      →  "date_de_vente"
"2ème trimestre"     →  "c_2eme_trimestre"
```

Règles appliquées dans l'ordre :
1. Normalisation Unicode NFKD (décomposition)
2. Encodage ASCII (suppression des accents)
3. Remplacement de tout caractère non alphanumérique par `_`
4. Fusion des underscores consécutifs
5. Préfixe `c_` si commence par un chiffre
6. Troncature à 54 caractères

### 12.2 Déduplication des noms (`dedupe_names`)

En cas de collision (deux colonnes produisant le même identifiant), un suffixe numérique est ajouté :
```
"Montant", "Montant"  →  "montant", "montant_2"
```

### 12.3 Token de dataset (`dataset_token`)

Chaque dataset reçoit un token unique combinant son nom scrubbed et un hash SHA-1 (10 caractères) :
```
"Ventes 2024"  →  "ventes_2024_a3f9c1b2d4"
```

### 12.4 Noms de tables SQL

| Type | Patron | Longueur max |
|------|--------|-------------|
| Table brute | `bi_raw_<token>` | 60 chars |
| Table nettoyée | `bi_clean_<token>` | 60 chars |
| Table de faits | `bi_fact_<token>` | 60 chars |
| Table dimension | `bi_dim_<col22>_<token24>` | 60 chars |

### 12.5 Sécurité des identifiants (`quote_identifier`)

Tout identifiant SQL est systématiquement entouré de backticks (`` ` ``). Si l'identifiant contient des caractères hors `[a-zA-Z0-9_]`, une `ValueError` est levée avant toute exécution SQL.

```python
quote_identifier("montant")     # → "`montant`"
quote_identifier("bad-name")    # → ValueError levée
```

---

## 13. Configuration & paramètres

**Fichier :** `bi_studio/config.py`

| Constante | Valeur | Description |
|-----------|--------|-------------|
| `MAX_IMPORT_ROWS` | `1 000` | Limite de lignes par fichier importé |
| `ALLOWED_IMPORT_EXTENSIONS` | `[".xlsx", ".xls"]` | Formats acceptés à l'import |
| `ALLOWED_DATASET_EXPORT_EXTENSIONS` | `[".xlsx"]` | Formats d'export dataset |
| `ALLOWED_DASHBOARD_EXPORT_EXTENSIONS` | `[".png"]` | Formats d'export dashboard |
| `DEFAULT_TOP_N` | `10` | Nombre de catégories par défaut dans les graphiques |
| `COHERE_API_KEY_ENV` | `"COHERE_API_KEY"` | Variable d'environnement clé API IA |

**Types de calcul supportés :**

```python
SUPPORTED_CALCULATIONS = {
    "Total":        "SUM",
    "Moyenne":      "AVG",
    "Minimum":      "MIN",
    "Maximum":      "MAX",
    "Nombre":       "COUNT",
    "Nombre unique":"COUNT DISTINCT",
}
```

**Types de graphiques supportés :**
`Bar`, `Line`, `Pie`, `Donut`, `Histogram`, `Gauge`, `Combined`, `Table`, `KPI Card`

---

## 14. Matrice des fichiers sources

| Fichier | Phase ETL | Responsabilité principale |
|---------|-----------|---------------------------|
| `services/etl.py` | Extract + Transform | Validation, lecture Excel, nettoyage, profiling |
| `services/warehouse.py` | Load | Création tables SQL, star schema, métadonnées |
| `services/naming.py` | Transverse | Identifiants SQL sécurisés et uniques |
| `services/query.py` | Serve | Agrégations SQL, KPIs, graphiques, pagination |
| `services/suggestion_engine.py` | Serve | Génération automatique KPIs, charts, dashboard |
| `services/export.py` | Serve | Export XLSX et PNG |
| `services/serialization.py` | Transverse | Sérialisation JSON, preview DataFrame |
| `services/permissions.py` | Transverse | Authentification et autorisation |
| `services/cleanup.py` | Transverse | Suppression en cascade (tables + DocTypes) |
| `services/cohere_service.py` | Serve | Analyse IA via API Cohere |
| `api/dataset.py` | Orchestrate | API REST, orchestration pipeline complet |
| `api/dashboard.py` | Serve | CRUD dashboards et widgets |
| `api/ai.py` | Serve | Déclenchement analyse IA |
| `api/admin.py` | Admin | Opérations batch et administration |
| `config.py` | Config | Constantes globales |
| `hooks.py` | Integration | Intégration framework Frappe |
| `install.py` | Setup | Installation : workspace, rôles |
| `doctype/bi_dataset/` | Metadata | DocType dataset principal |
| `doctype/bi_dataset_column/` | Metadata | Colonnes et profils |
| `doctype/bi_import_job/` | Metadata | Traçabilité des imports |
| `doctype/bi_warehouse_model/` | Metadata | Schéma warehouse |
| `doctype/bi_fact_table/` | Metadata | Métadonnées table de faits |
| `doctype/bi_dimension_table/` | Metadata | Métadonnées tables de dimensions |
| `doctype/bi_kpi_definition/` | Analytics | Définitions KPI |
| `doctype/bi_chart_definition/` | Analytics | Définitions graphiques |
| `doctype/bi_dashboard/` | Presentation | Tableaux de bord |
| `doctype/bi_dashboard_widget/` | Presentation | Widgets de dashboard |
| `doctype/bi_ai_analysis/` | AI | Analyses textuelles IA |
| `doctype/bi_favorite/` | UX | Favoris utilisateur |

---

*Documentation générée depuis l'analyse statique du code source de BI Studio — `apps/bi_studio/`*
