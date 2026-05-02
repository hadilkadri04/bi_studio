# Tableaux de Bord BI Studio — Documentation GIMSI

---

## 1. Introduction générale

Le présent document décrit, selon la démarche GIMSI (Généralisation, Identification, Médiation, Système d'information, Implantation), les tableaux de bord implémentés au sein de la plateforme **BI Studio**, développée sur le framework Frappe. Trois tableaux de bord distincts ont été identifiés à partir de l'analyse du code source :

1. **Le Dashboard Suggéré** — généré automatiquement par le moteur de suggestion du système à la suite de l'importation d'un jeu de données ;
2. **Le Dashboard Utilisateur** — créé manuellement par l'analyste, offrant une personnalisation totale des indicateurs et des visualisations ;
3. **Le Dashboard Admin** — réservé aux administrateurs système (rôle `System Manager`), il offre une vue de supervision globale de la plateforme : utilisation des datasets, activité des imports, tableaux de bord créés et analyses IA générées.

Chaque tableau de bord est documenté selon les étapes GIMSI : définition des objectifs, construction du tableau de bord, sélection des indicateurs et collecte de l'information.

---

## 4.3.4 Dashboard Suggéré (Système)

Le Dashboard Suggéré est la première interface analytique présentée à l'utilisateur après l'importation d'un fichier Excel. Il est généré automatiquement par le moteur de suggestion (`suggestion_engine.py`) en analysant le profil des colonnes du jeu de données (colonnes numériques, catégorielles, et temporelles). Ce tableau de bord offre une vue d'ensemble immédiate et pertinente sans qu'aucune configuration préalable ne soit requise.

---

### 4.3.4.2 Objectives Definition

L'objectif principal du Dashboard Suggéré est de fournir à l'analyste une lecture analytique immédiate et structurée du jeu de données importé. Plus précisément, ce tableau de bord vise à :

- Synthétiser les métriques clés sous forme d'indicateurs KPI (jusqu'à cinq totaux pour les colonnes numériques) ;
- Visualiser l'évolution temporelle de la métrique principale à travers un graphique linéaire ;
- Présenter le classement des catégories dominantes par une représentation en barres (Top N) ;
- Illustrer la répartition proportionnelle des catégories à faible cardinalité (≤ 8 valeurs distinctes) via un graphique en anneau (Donut) ;
- Analyser la distribution statistique d'une variable numérique à travers un histogramme à intervalles ;
- Permettre la comparaison croisée de deux métriques numériques au moyen d'un graphique combiné (barre + ligne).

---

### 4.3.4.3 Dashboard Construction

#### 4.3.4.3.1 Dashboard Functions

Le Dashboard Suggéré remplit les fonctions analytiques suivantes, toutes automatisées par le système :

| Fonction | Description |
|----------|-------------|
| **Profilage des colonnes** | Détection automatique du type de chaque colonne (numérique, date, catégorie) via les ratios de conversion Pandas lors de l'import ETL |
| **Génération de KPIs** | Création de cartes KPI pour les cinq premières colonnes numériques, chacune calculée via `SUM()` sur la table nettoyée |
| **Génération de graphiques** | Création automatique de 4 à 6 graphiques selon la composition du dataset (présence de dates, de catégories, de plusieurs numériques) |
| **Mise en page automatique** | Disposition en grille responsive : les KPIs en bandeau supérieur, les graphiques en grille à 6 colonnes de largeur |
| **Export PNG** | Capture et sauvegarde du tableau de bord sous forme d'image via `export_dashboard_png` |
| **Rafraîchissement** | Recalcul des valeurs à chaque consultation via requêtes SQL directes sur la `clean_table` |

#### 4.3.4.3.2 Dashboard Structure

| Dashboard | Objective | KPI |
|-----------|-----------|-----|
| Dashboard Suggéré | Fournir une vue analytique immédiate après importation du dataset | Total des colonnes numériques (≤ 5), calculés par `SUM()` |
| Graphique d'évolution | Visualiser la tendance temporelle de la métrique principale | Évolution de `[colonne numérique 1]` selon `[colonne date 1]` |
| Graphique Top N | Identifier les catégories dominantes | Somme de `[métrique]` par `[catégorie]`, triée décroissante, limitée à 10 |
| Graphique Répartition | Mesurer la distribution proportionnelle par catégorie | Part de `[métrique]` par catégorie à cardinalité ≤ 8 |
| Histogramme | Analyser la distribution statistique d'une variable | Fréquence par intervalle sur `[colonne numérique]` (4 à 10 buckets) |
| Graphique Combiné | Comparer deux métriques numériques | `[métrique 1]` (barre) + `[métrique 2]` (ligne) par `[axe temporel ou catégoriel]` |

---

### 4.3.4.4 Selection of Indicators

| ID | Indicator | Principle | How to Obtain |
|----|-----------|-----------|---------------|
| I-S1 | Total `[Colonne Numérique]` | Agrégation totale — somme de toutes les valeurs non nulles de la colonne | `SELECT SUM(column_name) FROM clean_table` |
| I-S2 | Évolution temporelle | Regroupement chronologique de la métrique principale — mise en évidence des variations dans le temps | `SELECT date_col, SUM(numeric_col) FROM clean_table GROUP BY date_col ORDER BY date_col ASC` |
| I-S3 | Top N par catégorie | Classement décroissant des catégories selon la valeur agrégée — identification des éléments les plus significatifs | `SELECT category_col, SUM(numeric_col) AS value FROM clean_table GROUP BY category_col ORDER BY value DESC LIMIT 10` |
| I-S4 | Répartition par catégorie | Distribution proportionnelle pour les catégories à faible cardinalité (≤ 8 valeurs distinctes) | `SELECT category_col, SUM(numeric_col) AS value FROM clean_table GROUP BY category_col ORDER BY value DESC LIMIT 8` |
| I-S5 | Distribution statistique | Histogramme à intervalles calculés dynamiquement — nombre de buckets = `min(10, max(4, √n))` | Requête récupérant toutes les valeurs non nulles ; découpage en intervalles égaux côté Python |
| I-S6 | Comparaison multi-métriques | Analyse croisée de deux colonnes numériques sur un axe commun (temporel ou catégoriel) | `SELECT axis_col, SUM(metric1) AS v1, SUM(metric2) AS v2 FROM clean_table GROUP BY axis_col` |

---

### 4.3.4.5 Information Gathering

| ID | Indicator | Source | Table(s) | Field(s) | Durability |
|----|-----------|--------|----------|----------|------------|
| I-S1 | Total numérique | BI Dataset (fichier Excel importé) | `clean_table` (nom dynamique lié au dataset), `tabBI Dataset Column` | `column_name` (`is_numeric = 1`), `column_label` | Statique — valeur recalculée à chaque consultation ; table régénérée à chaque nouvel import |
| I-S2 | Évolution temporelle | BI Dataset | `clean_table`, `tabBI Dataset Column` | `column_name` (`is_date = 1`), `column_name` (`is_numeric = 1`) | Statique |
| I-S3 | Top N catégorie | BI Dataset | `clean_table`, `tabBI Dataset Column` | `column_name` (`is_category = 1`), `column_name` (`is_numeric = 1`) | Statique |
| I-S4 | Répartition | BI Dataset | `clean_table`, `tabBI Dataset Column` | `column_name` (`is_category = 1`, `distinct_count ≤ 8`) | Statique |
| I-S5 | Histogramme | BI Dataset | `clean_table` | `column_name` (`is_numeric = 1`) — toutes les valeurs non nulles extraites en Python | Statique |
| I-S6 | Comparaison | BI Dataset | `clean_table`, `tabBI Dataset Column` | `column_name` (`is_numeric = 1`) — deux premières colonnes numériques du profil | Statique |
| Méta-config | Structure du tableau de bord | Frappe DB | `tabBI Dashboard`, `tabBI Dashboard Widget`, `tabBI KPI Definition`, `tabBI Chart Definition` | `widgets_json`, `layout_json`, `filters_json`, `calculation_type`, `chart_type` | Persistante — sauvegardée en base après génération |

---

## 4.3.5 Dashboard Utilisateur

Le Dashboard Utilisateur représente l'espace analytique personnalisé de l'analyste. Contrairement au tableau de bord suggéré, il est entièrement configuré par l'utilisateur, qui choisit librement les indicateurs à afficher, les types de visualisation, la mise en page et les filtres applicables. Ce tableau de bord est créé via l'API `create_dashboard` et stocké dans le DocType `BI Dashboard` avec le type `User Created`.

---

### 4.3.5.2 Objectives Definition

Le Dashboard Utilisateur a pour objectif de répondre aux besoins analytiques spécifiques de chaque analyste, en lui offrant une liberté totale de configuration. Il vise à :

- Permettre la sélection libre des métriques à surveiller parmi toutes les colonnes du dataset ;
- Offrir un choix parmi neuf types de graphiques adaptés à différentes problématiques analytiques ;
- Appliquer des calculs d'agrégation personnalisés (Total, Moyenne, Minimum, Maximum, Nombre, Nombre unique) ;
- Configurer des filtres statiques ou dynamiques pour restreindre l'analyse à un sous-ensemble de données ;
- Organiser librement la disposition des widgets dans une grille responsive ;
- Exporter le tableau de bord personnalisé au format PNG pour le reporting.

---

### 4.3.5.3 Dashboard Construction

#### 4.3.5.3.1 Dashboard Functions

| Fonction | Description |
|----------|-------------|
| **Création de widgets KPI** | Ajout de cartes de métriques avec choix du champ source, du type de calcul et du format d'affichage (Nombre, Devise, Pourcentage) |
| **Création de graphiques** | Sélection parmi 9 types : Bar, Line, Pie, Donut, Histogram, Gauge, Combined, Table, KPI Card |
| **Paramétrage du calcul** | Choix de la fonction d'agrégation : Total (SUM), Moyenne (AVG), Minimum (MIN), Maximum (MAX), Nombre (COUNT), Nombre unique (COUNT DISTINCT) |
| **Filtrage des données** | Application de filtres JSON statiques (`filters_json`) ou dynamiques (`dynamic_filters_json`) sur la requête SQL |
| **Gestion de la mise en page** | Positionnement des widgets via `layout_json` (grille à largeur configurable) |
| **Top N configurable** | Limitation des résultats au Top N éléments (défaut : 10) pour les graphiques en barres ou catégoriels |
| **Export PNG** | Capture du tableau de bord en image pour intégration dans des rapports |
| **Mise à jour des widgets** | Modification, ajout ou suppression de widgets via `save_widget_config` |

#### 4.3.5.3.2 Dashboard Structure

| Dashboard | Objective | KPI |
|-----------|-----------|-----|
| Widget KPI Personnalisé | Afficher une métrique agrégée selon le calcul choisi par l'utilisateur | Valeur calculée par `{SUM/AVG/MIN/MAX/COUNT/COUNT DISTINCT}({champ})` |
| Graphique en Barres | Comparer des valeurs agrégées entre catégories | Top N de `[champ valeur]` par `[champ catégorie]` |
| Graphique Linéaire | Visualiser l'évolution d'une métrique sur l'axe temporel ou catégoriel | Agrégat de `[métrique]` par `[axe]`, trié chronologiquement |
| Graphique Circulaire (Pie) | Représenter la distribution proportionnelle d'une variable | Parts relatives de `[métrique]` par `[catégorie]` |
| Graphique en Anneau (Donut) | Visualisation proportionnelle avec espace central | Identique au Pie avec rendu Donut |
| Histogramme | Analyser la distribution de fréquence d'une variable continue | Découpage en intervalles dynamiques avec comptage |
| Jauge (Gauge) | Mesurer l'avancement d'une métrique par rapport à une cible | Valeur agrégée normalisée sur une échelle |
| Graphique Combiné | Comparer deux métriques sur un axe commun | `[métrique 1]` (Bar) + `[métrique 2]` (Line) |
| Tableau (Table) | Afficher les données brutes paginées avec tri et recherche | Extraction directe de la `clean_table` avec pagination |

---

### 4.3.5.4 Selection of Indicators

| ID | Indicator | Principle | How to Obtain |
|----|-----------|-----------|---------------|
| I-U1 | KPI Total | Somme de toutes les valeurs d'une colonne numérique | `SELECT SUM(value_field) FROM clean_table` |
| I-U2 | KPI Moyenne | Valeur moyenne d'une colonne numérique | `SELECT AVG(value_field) FROM clean_table` |
| I-U3 | KPI Minimum | Valeur la plus faible observée | `SELECT MIN(value_field) FROM clean_table` |
| I-U4 | KPI Maximum | Valeur la plus élevée observée | `SELECT MAX(value_field) FROM clean_table` |
| I-U5 | KPI Nombre | Décompte total des enregistrements | `SELECT COUNT(*) FROM clean_table` |
| I-U6 | KPI Nombre unique | Cardinalité d'une colonne catégorielle | `SELECT COUNT(DISTINCT value_field) FROM clean_table` |
| I-U7 | Graphique catégoriel | Agrégat par catégorie, trié décroissant, limité à Top N | `SELECT cat, AGG(val) AS value FROM clean_table GROUP BY cat ORDER BY value DESC LIMIT N` |
| I-U8 | Graphique temporel | Agrégat par date, trié chronologiquement | `SELECT date_col, AGG(val) AS value FROM clean_table GROUP BY date_col ORDER BY date_col ASC LIMIT N` |
| I-U9 | Tableau paginé | Données brutes filtrées, triées, paginées | `SELECT * FROM clean_table WHERE … ORDER BY … LIMIT page_length OFFSET start` |

---

### 4.3.5.5 Information Gathering

| ID | Indicator | Source | Table(s) | Field(s) | Durability |
|----|-----------|--------|----------|----------|------------|
| I-U1 à I-U6 | KPIs personnalisés | BI Dataset (fichier Excel importé) | `clean_table` (dynamique), `tabBI Dataset Column` | `column_name` défini par l'utilisateur, `is_numeric`, `is_category`, `is_date` | Statique — recalculé à chaque consultation |
| I-U7 | Graphique catégoriel | BI Dataset | `clean_table` | `category_field`, `value_field`, `top_n` (défaut : 10) | Statique |
| I-U8 | Graphique temporel | BI Dataset | `clean_table` | `category_field` (`is_date = 1`), `value_field` | Statique |
| I-U9 | Tableau paginé | BI Dataset | `clean_table` | Toutes colonnes listées dans `tabBI Dataset Column` | Statique — rafraîchi à chaque navigation |
| Méta-config | Configuration du tableau de bord | Frappe DB | `tabBI Dashboard`, `tabBI Dashboard Widget` | `dashboard_name`, `description`, `dashboard_type = "User Created"`, `widgets_json`, `filters_json`, `layout_json` | Persistante — sauvegardée et modifiable |

---

## 4.3.6 Dashboard Admin

Le Dashboard Admin est une interface de supervision réservée aux utilisateurs possédant le rôle `System Manager` ou le compte `Administrator`. Il est alimenté par l'API `get_admin_dashboard_summary()` définie dans `admin.py` et offre à l'administrateur une vision globale de l'état de la plateforme BI Studio : volumes de données importées, taux d'utilisation des datasets, activité des imports dans le temps et contribution des utilisateurs aux analyses IA. Contrairement aux deux tableaux de bord précédents, le Dashboard Admin ne porte pas sur un dataset métier spécifique mais sur les **métadonnées de la plateforme** elle-même.

---

### 4.3.6.2 Objectives Definition

Le Dashboard Admin vise à fournir à l'administrateur système une vue de contrôle complète sur l'exploitation de la plateforme BI Studio. Ses objectifs spécifiques sont les suivants :

- Quantifier l'ensemble des ressources créées sur la plateforme (datasets, tableaux de bord, analyses IA) ;
- Mesurer le taux d'utilisation des datasets (datasets liés à au moins un dashboard vs datasets orphelins) ;
- Suivre l'activité des imports de fichiers sur des fenêtres temporelles : jour courant, semaine, mois ;
- Identifier la période de pic d'importation afin d'anticiper la charge serveur ;
- Identifier le principal utilisateur des analyses IA et sa part relative ;
- Fournir une vue chronologique des imports (`get_imports_over_time`) avec granularité jour / semaine / mois ;
- Permettre la supervision complète de toutes les ressources (datasets, dashboards, analyses IA, jobs d'import) avec possibilité de suppression en cascade.

---

### 4.3.6.3 Dashboard Construction

#### 4.3.6.3.1 Dashboard Functions

| Fonction | Description |
|----------|-------------|
| **Contrôle d'accès** | Vérification du rôle `System Manager` via `ensure_admin()` avant tout accès aux données |
| **Résumé global** | Agrégation des compteurs plateforme : datasets, dashboards, analyses IA — via `get_admin_dashboard_summary()` |
| **Taux d'utilisation datasets** | Calcul du ratio datasets utilisés / non utilisés via requête SQL `COUNT(DISTINCT dataset)` sur `tabBI Dashboard` |
| **Top utilisateur IA** | Identification de l'utilisateur ayant généré le plus d'analyses IA via `Counter` sur le champ `owner` |
| **Activité des imports** | Décompte des imports pour aujourd'hui, la semaine et le mois courants, identification du pic via `get_imports_over_time_summary()` |
| **Graphique temporel des imports** | Série chronologique des imports par période (jour/semaine/mois) sur une plage de dates configurable via `get_imports_over_time()` |
| **Supervision des ressources** | Listing complet de tous les datasets, dashboards et analyses IA via `get_all_datasets()`, `get_all_dashboards()`, `get_all_ai_analyses()` |
| **Journal des imports récents** | Consultation des 50 derniers jobs d'import avec statut, durée, nombre de lignes et messages d'erreur |
| **Suppression en cascade** | Suppression sécurisée de tout dataset, dashboard ou analyse IA avec propagation aux entités liées |

#### 4.3.6.3.2 Dashboard Structure

| Dashboard | Objective | KPI |
|-----------|-----------|-----|
| Vue globale plateforme | Synthétiser l'état général de la plateforme en un coup d'œil | Total Datasets, Total Dashboards, Total Analyses IA |
| Taux d'utilisation des datasets | Mesurer la proportion de datasets effectivement exploités dans des dashboards | Datasets utilisés (%), Datasets orphelins (count) |
| Activité des imports | Surveiller le rythme d'importation de données dans la plateforme | Imports aujourd'hui, cette semaine, ce mois ; date du pic |
| Évolution temporelle des imports | Visualiser la courbe d'activité des imports sur une période personnalisable | Nombre d'imports par jour / semaine / mois (graphique linéaire) |
| Top utilisateur IA | Identifier le principal consommateur du moteur d'analyse IA | Utilisateur le plus actif (nom, nb analyses, % du total) |
| Journal des imports récents | Surveiller l'état et les erreurs des derniers travaux d'import | Statut (Running / Success / Failed), durée, lignes importées |

---

### 4.3.6.4 Selection of Indicators

| ID | Indicator | Principle | How to Obtain |
|----|-----------|-----------|---------------|
| I-AD1 | Total Datasets | Décompte de l'ensemble des jeux de données créés sur la plateforme | `frappe.db.count("BI Dataset")` |
| I-AD2 | Total Dashboards | Décompte de tous les tableaux de bord, qu'ils soient suggérés ou utilisateurs | `frappe.db.count("BI Dashboard")` |
| I-AD3 | Total Analyses IA | Décompte de toutes les analyses générées par le moteur Cohere | `frappe.db.count("BI AI Analysis")` |
| I-AD4 | Datasets utilisés | Nombre de datasets liés à au moins un dashboard — mesure de l'exploitation réelle | `SELECT COUNT(DISTINCT dataset) FROM tabBI Dashboard WHERE dataset IS NOT NULL` |
| I-AD5 | Datasets orphelins | Datasets non référencés dans aucun dashboard — détection des ressources inutilisées | `total_datasets − datasets_utilisés` |
| I-AD6 | Taux d'utilisation (%) | Part des datasets effectivement exploités | `(datasets_utilisés / total_datasets) × 100` |
| I-AD7 | Imports aujourd'hui | Nombre de jobs d'import lancés à la date du jour | Filtrage sur `started_at = nowdate()` dans `tabBI Import Job` |
| I-AD8 | Imports cette semaine | Imports des 7 derniers jours | Filtrage `started_at >= nowdate() − 6 jours` |
| I-AD9 | Imports ce mois | Imports depuis le 1er du mois courant | Filtrage `started_at >= premier jour du mois` |
| I-AD10 | Période de pic | Date ayant enregistré le plus grand nombre d'imports | `Counter(dates).most_common(1)` sur `started_at` |
| I-AD11 | Top utilisateur IA | Utilisateur ayant généré le plus d'analyses IA et sa part relative | `Counter(owner).most_common(1)` sur `tabBI AI Analysis` |
| I-AD12 | Évolution temporelle imports | Série chronologique des imports par granularité (jour/semaine/mois) sur plage personnalisable | Agrégation par période sur `tabBI Import Job.started_at` avec `defaultdict(int)` |

---

### 4.3.6.5 Information Gathering

| ID | Indicator | Source | Table(s) | Field(s) | Durability |
|----|-----------|--------|----------|----------|------------|
| I-AD1 | Total Datasets | Frappe DB | `tabBI Dataset` | `name` (COUNT) | Temps réel — recalculé à chaque appel |
| I-AD2 | Total Dashboards | Frappe DB | `tabBI Dashboard` | `name` (COUNT) | Temps réel |
| I-AD3 | Total Analyses IA | Frappe DB | `tabBI AI Analysis` | `name` (COUNT) | Temps réel |
| I-AD4 | Datasets utilisés | Frappe DB | `tabBI Dashboard` | `dataset` (COUNT DISTINCT, WHERE NOT NULL) | Temps réel |
| I-AD5 | Datasets orphelins | Calcul Python | `tabBI Dataset`, `tabBI Dashboard` | `name`, `dataset` | Temps réel (dérivé de I-AD1 et I-AD4) |
| I-AD6 | Taux d'utilisation | Calcul Python | `tabBI Dataset`, `tabBI Dashboard` | `name`, `dataset` | Temps réel |
| I-AD7 à I-AD10 | Activité des imports | Frappe DB | `tabBI Import Job` | `started_at`, `creation`, `status` | Temps réel — fenêtres glissantes calculées à chaque appel |
| I-AD11 | Top utilisateur IA | Frappe DB | `tabBI AI Analysis` | `owner` | Temps réel |
| I-AD12 | Évolution temporelle | Frappe DB | `tabBI Import Job` | `started_at`, `status` — filtré par `date_from` / `date_to`, groupé par `group_by` (day/week/month) | Temps réel — plage personnalisable par l'administrateur |
| Supervision datasets | Liste complète des datasets | Frappe DB | `tabBI Dataset` | `name`, `dataset_name`, `status`, `owner`, `row_count`, `column_count`, `imported_at`, `modified` | Temps réel |
| Supervision dashboards | Liste complète des dashboards | Frappe DB | `tabBI Dashboard` | `name`, `dashboard_name`, `dataset`, `dashboard_type`, `owner`, `created_at`, `modified` | Temps réel |
| Supervision imports | Journal des 50 derniers imports | Frappe DB | `tabBI Import Job` | `name`, `dataset`, `source_file`, `imported_by`, `status`, `started_at`, `finished_at`, `row_count`, `column_count`, `error_message` | Temps réel |

---

## Synthèse comparative des tableaux de bord

| Critère | Dashboard Suggéré | Dashboard Utilisateur | Dashboard Admin |
|---------|-------------------|----------------------|-----------------|
| **Mode de création** | Automatique (post-import) | Manuel (par l'utilisateur) | Automatique (lecture plateforme) |
| **Portée des données** | Dataset métier importé | Dataset métier importé | Métadonnées de la plateforme |
| **Source principale** | `clean_table` (ETL) | `clean_table` (ETL) | `tabBI Dataset`, `tabBI Dashboard`, `tabBI Import Job`, `tabBI AI Analysis` |
| **Calcul SQL** | Agrégations sur `clean_table` | Agrégations sur `clean_table` | COUNT, COUNT DISTINCT sur tables Frappe |
| **Durabilité des données** | Statique / recalculé à chaque vue | Statique / recalculé à chaque vue | Temps réel — aucune mise en cache |
| **Accès** | Tout utilisateur authentifié (propriétaire) | Tout utilisateur authentifié (propriétaire) | `System Manager` / `Administrator` uniquement |
| **Nombre de KPIs** | ≤ 5 totaux numériques | Illimité (au choix) | 12 indicateurs de supervision |
| **Types de visualisation** | Line, Bar, Donut, Histogram, Combined | 9 types disponibles | Compteurs, taux, série temporelle des imports |
| **Export** | PNG | PNG | Non disponible |
| **Suppression** | Par le propriétaire | Par le propriétaire | Suppression en cascade par l'admin (tous les utilisateurs) |
