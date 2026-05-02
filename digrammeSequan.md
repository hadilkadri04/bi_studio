# Diagrammes de Séquence — BI Studio

**Application :** BI Studio
**Framework :** Frappe / ERPNext 15
**Date de rédaction :** 02 mai 2026
**Version :** 1.0

---

## 1. Introduction

Un **diagramme de séquence** est un diagramme d'interaction UML qui modélise le comportement dynamique d'un système en représentant l'échange chronologique de messages entre ses participants. Contrairement au diagramme de classes — qui décrit la structure statique — le diagramme de séquence capture **qui fait quoi, dans quel ordre et avec quelles données**, pour un scénario d'utilisation précis.

Dans le contexte de BI Studio, chaque diagramme de séquence illustre un **cas d'utilisation** du système en faisant apparaître les quatre couches architecturales de l'application :

| Couche | Participants représentés | Rôle dans le diagramme |
|--------|--------------------------|------------------------|
| **Acteur** | Utilisateur, Administrateur | Déclencheur externe de l'interaction |
| **Interface (Frontend)** | SPA `bi_studio.js` (BIStudioApp) | Point d'entrée côté navigateur ; appelle l'API via `frappe.call()` |
| **Contrôleur API** | DatasetAPI, DashboardAPI, AIAnalysisAPI, AdminAPI, FavoritesAPI | Fonctions Python `@frappe.whitelist()` exposées en REST |
| **Services métier** | ETLService, WarehouseService, QueryService, SuggestionEngine, CohereService, PermissionService, CleanupService, ExportService | Logique métier pure, sans état |
| **Persistance** | DocTypes Frappe (BIDataset, BIDashboard…) et tables SQL analytiques (`bi_clean_*`, `bi_fact_*`, `bi_dim_*`) | Base de données MariaDB gérée par l'ORM Frappe |

Les diagrammes suivants couvrent l'intégralité des **25 cas d'utilisation** identifiés, regroupés en six sections thématiques :

1. Gestion des jeux de données (§ 3.1)
2. Gestion des tableaux de bord (§ 3.2)
3. Gestion des widgets (§ 3.3)
4. Analyse des données avec l'IA (§ 3.4)
5. Gestion des favoris (§ 3.5)
6. Administration de la plateforme (§ 3.6)

---

## 2. Conventions graphiques

| Symbole PlantUML | Signification |
|------------------|---------------|
| `->` flèche pleine | Message synchrone (appel de méthode, requête HTTP) |
| `-->` flèche pointillée | Retour de valeur ou réponse |
| `activate / deactivate` | Durée de vie active d'un participant |
| `alt / else` | Scénario alternatif conditionnel |
| `group` | Regroupement logique d'étapes |
| `note` | Annotation explicative |
| `database` | Table ou document persisté en base |

---

## 3. Diagrammes de séquence

---

### 3.1 Gestion des jeux de données

---

#### 3.1.1 — Prévisualiser un fichier Excel

```plantuml
@startuml SD_01_Preview_Dataset
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam BoxPadding 10
skinparam SequenceGroupBorderColor #555555
skinparam SequenceGroupFontSize 12
skinparam ArrowColor #333333
skinparam LifeLineBorderColor #888888
skinparam NoteBackgroundColor #FFFFEE
skinparam NoteBorderColor #AAAAAA

title SD-01 : Prévisualiser un fichier Excel

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "ETLService\n(etl.py)" as ETL
database "File\n(Frappe)" as FileDB

U -> FE : Sélectionne un fichier .xlsx\net clique sur « Prévisualiser »
activate FE

FE -> API : frappe.call(preview_dataset,\n{file_url, file_name})
activate API

API -> ETL : validate_extension(file_name)
activate ETL
ETL --> API : OK / Erreur format
deactivate ETL

alt Format invalide (.csv, .pdf…)
  API --> FE : {error: "Format non supporté"}
  FE --> U : Affiche message d'erreur
else Format valide (.xlsx / .xls)
  API -> ETL : resolve_file(file_url, file_name)
  activate ETL
  ETL -> FileDB : frappe.get_doc("File", file_url)
  FileDB --> ETL : FileDoc (path)
  ETL --> API : (file_doc, disk_path)
  deactivate ETL

  API -> ETL : read_excel_file(disk_path)
  activate ETL
  note right of ETL : pandas.read_excel()\nlimite MAX_IMPORT_ROWS
  ETL --> API : raw_df (DataFrame)
  deactivate ETL

  API -> ETL : clean_dataframe(raw_df)
  activate ETL
  note right of ETL : Déduplication colonnes,\ndétection types,\nprofilage statistique
  ETL --> API : (clean_df, profiles[])
  deactivate ETL

  API --> FE : {file, file_url, file_name,\ntotal_rows, total_columns,\ncolumns[], preview[20 lignes]}
  deactivate API

  FE --> U : Affiche aperçu tabulaire\navec types de colonnes détectés
end
deactivate FE

@enduml
```

---

#### 3.1.2 — Importer un jeu de données

```plantuml
@startuml SD_02_Import_Dataset
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam BoxPadding 10
skinparam ArrowColor #333333
skinparam LifeLineBorderColor #888888
skinparam NoteBackgroundColor #FFFFEE
skinparam NoteBorderColor #AAAAAA

title SD-02 : Importer un jeu de données (pipeline ETL complet)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "ETLService\n(etl.py)" as ETL
entity "WarehouseService\n(warehouse.py)" as WH
entity "SuggestionEngine\n(suggestion_engine.py)" as SE
database "BIDataset" as DS
database "BIDatasetColumn" as DSC
database "BIImportJob" as IJ
database "BIWarehouseModel\nBIFactTable\nBIDimensionTable" as WM
database "BIKPIDefinition\nBIChartDefinition" as KD
database "BIDashboard\nBIDashboardWidget" as DBD
database "bi_raw_*\nbi_clean_*\nbi_fact_*\nbi_dim_*\n(tables SQL)" as SQL

U -> FE : Saisit nom, description, tags\net confirme l'import
activate FE

FE -> API : frappe.call(import_dataset,\n{file_url, file_name,\ndataset_name, description, tags})
activate API

group Création initiale du dataset
  API -> DS : frappe.new_doc("BI Dataset")\nstatus = "Processing"
  activate DS
  DS --> API : dataset_doc
  deactivate DS
end

group Pipeline ETL
  API -> ETL : validate_extension(file_name)
  activate ETL
  ETL --> API : OK
  deactivate ETL

  API -> ETL : resolve_file(file_url, file_name)
  activate ETL
  ETL --> API : (file_doc, disk_path)
  deactivate ETL

  API -> ETL : create_import_job(file_doc)
  activate ETL
  ETL -> IJ : frappe.new_doc("BI Import Job")\nstatus = "Running"\nstarted_at = now()
  IJ --> ETL : import_job
  ETL --> API : import_job
  deactivate ETL

  API -> ETL : read_excel_file(disk_path)
  activate ETL
  ETL --> API : raw_df
  deactivate ETL

  API -> ETL : clean_dataframe(raw_df)
  activate ETL
  note right of ETL : Nettoyage, déduplication,\ndétection de types (Number/Date/Text),\nprofilage (distinct, nulls, exemples)
  ETL --> API : (clean_df, profiles[])
  deactivate ETL

  API -> ETL : build_dataset_columns(dataset_doc, profiles)
  activate ETL
  ETL -> DSC : Insère lignes BIDatasetColumn\npour chaque profil de colonne
  DSC --> ETL : OK
  ETL --> API : OK
  deactivate ETL
end

group Création des tables analytiques SQL
  API -> WH : create_analytical_tables(\ndataset_doc, raw_df, clean_df, profiles)
  activate WH
  WH -> SQL : CREATE TABLE bi_raw_<token>
  WH -> SQL : CREATE TABLE bi_clean_<token> (typé)
  WH -> SQL : CREATE TABLE bi_dim_<col>_<token> (par colonne catégorie/date)
  WH -> SQL : CREATE TABLE bi_fact_<token> (FK vers dimensions)
  SQL --> WH : tables créées

  WH -> WM : frappe.new_doc("BI Warehouse Model")\nfrappe.new_doc("BI Fact Table")\nfrappe.new_doc("BI Dimension Table") x N
  WM --> WH : docs créés
  WH --> API : model_dict
  deactivate WH
end

group Génération automatique (KPIs / Graphiques / Dashboard suggéré)
  API -> SE : generate_definitions(dataset_doc, profiles)
  activate SE
  SE -> KD : Crée jusqu'à 5 BIKPIDefinition\n(Total par colonne numérique)
  SE -> KD : Crée BIChartDefinition\n(Line, Bar, Donut, Histogram, Combined)
  KD --> SE : definitions
  SE --> API : (kpis[], charts[])
  deactivate SE

  API -> SE : generate_suggested_dashboard(dataset_doc, import_job)
  activate SE
  SE -> DBD : frappe.new_doc("BI Dashboard")\ndashboard_type = "System Suggested"\nwidgets_json, layout_json
  DBD --> SE : dashboard_doc
  SE --> API : dashboard_doc
  deactivate SE
end

group Finalisation
  API -> DS : dataset_doc.status = "Ready"\ndataset_doc.save()
  DS --> API : OK

  API -> IJ : import_job.status = "Success"\nimport_job.finished_at = now()
  IJ --> API : OK
end

API --> FE : {dataset, dataset_name,\nsuggested_dashboard, route}
deactivate API

FE --> U : Redirige vers la page de détail\ndu jeu de données
deactivate FE

@enduml
```

---

#### 3.1.3 — Consulter un jeu de données

```plantuml
@startuml SD_03_Get_Dataset_Detail
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-03 : Consulter un jeu de données

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "QueryService\n(query.py)" as QS
database "BIDataset\nBIDatasetColumn" as DS
database "BIKPIDefinition\nBIChartDefinition" as KD
database "bi_clean_*\n(table SQL)" as SQL

U -> FE : Clique sur un dataset dans la liste
activate FE

FE -> API : frappe.call(get_dataset_detail,\n{dataset_name, start, page_length,\nsearch, order_by, order_dir})
activate API

API -> PS : ensure_dataset_access(dataset_name, write=False)
activate PS
PS -> DS : frappe.get_doc("BI Dataset", name)
DS --> PS : dataset_doc
PS --> API : dataset_doc (ou PermissionError)
deactivate PS

alt Accès refusé
  API --> FE : {error: "Accès non autorisé"}
  FE --> U : Message d'erreur 403
else Accès autorisé
  API -> QS : get_dataset_columns(dataset_name)
  activate QS
  QS -> DS : frappe.get_all("BI Dataset Column", …)
  DS --> QS : columns[]
  QS --> API : columns[]
  deactivate QS

  API -> QS : get_clean_rows(dataset_doc,\nstart, page_length, search,\norder_by, order_dir)
  activate QS
  QS -> SQL : SELECT * FROM bi_clean_<token>\nWHERE … LIMIT … OFFSET …
  SQL --> QS : rows[]
  QS --> API : {columns, rows, total}
  deactivate QS

  API -> KD : frappe.get_all("BI KPI Definition", …)
  KD --> API : kpis[]

  API -> KD : frappe.get_all("BI Chart Definition", …)
  KD --> API : charts[]

  API --> FE : {dataset, columns,\ncleaned_data, kpis, charts,\nsuggested_dashboard, is_favorite}
  deactivate API

  FE --> U : Affiche page de détail :\nMétadonnées, profils colonnes,\naperçu données, KPIs, graphiques
end
deactivate FE

@enduml
```

---

#### 3.1.4 — Renommer un jeu de données

```plantuml
@startuml SD_04_Rename_Dataset
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-04 : Renommer un jeu de données

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDataset" as DS

U -> FE : Clique sur « Éditer » et modifie\nnom / description / tags
activate FE

FE -> API : frappe.call(rename_dataset,\n{dataset_name, new_name,\ndescription, tags})
activate API

API -> PS : ensure_dataset_access(dataset_name, write=True)
activate PS
PS --> API : dataset_doc (ou PermissionError)
deactivate PS

alt Nouveau nom vide
  API --> FE : {error: "Le nom ne peut pas être vide"}
  FE --> U : Affiche message de validation
else Nom valide
  API -> DS : dataset_doc.dataset_name = new_name\ndataset_doc.description = …\ndataset_doc.tags = …\ndataset_doc.save()
  DS --> API : {name, dataset_name}

  API --> FE : {name, dataset_name}
  deactivate API

  FE --> U : Rafraîchit l'affichage
end
deactivate FE

@enduml
```

---

#### 3.1.5 — Exporter un jeu de données

```plantuml
@startuml SD_05_Export_Dataset
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-05 : Exporter un jeu de données (Excel)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "ExportService\n(export.py)" as ES
entity "PermissionService\n(permissions.py)" as PS
database "BIDataset" as DS
database "bi_clean_*\n(table SQL)" as SQL
database "File\n(Frappe)" as FileDB

U -> FE : Clique sur « Exporter »
activate FE

FE -> API : frappe.call(export_clean_dataset,\n{dataset_name})
activate API

API -> ES : export_clean_dataset_file(dataset_name)
activate ES

ES -> PS : ensure_dataset_access(dataset_name)
activate PS
PS -> DS : frappe.get_doc("BI Dataset", name)
DS --> PS : dataset_doc
PS --> ES : dataset_doc
deactivate PS

ES -> SQL : SELECT * FROM bi_clean_<token>
SQL --> ES : rows[]

note right of ES : pandas.DataFrame\nopenpyxl → .xlsx en mémoire

ES -> FileDB : frappe.new_doc("File")\nprivate = 1\ncontent = xlsx_bytes
FileDB --> ES : {file_url, file_name}

ES --> API : {file_url, file_name}
deactivate ES

API --> FE : {file_url, file_name}
deactivate API

FE --> U : Déclenche le téléchargement du .xlsx
deactivate FE

@enduml
```

---

#### 3.1.6 — Supprimer un jeu de données (cascade)

```plantuml
@startuml SD_06_Delete_Dataset
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-06 : Supprimer un jeu de données (suppression en cascade)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "CleanupService\n(cleanup.py)" as CS
entity "WarehouseService\n(warehouse.py)" as WH
database "BIDashboard\nBIAIAnalysis\nBIFavorite" as DBD
database "BIKPIDefinition\nBIChartDefinition\nBIWarehouseModel\nBIFactTable\nBIDimensionTable" as KD
database "BIDataset\nBIDatasetColumn\nBIImportJob" as DS
database "bi_raw_*\nbi_clean_*\nbi_fact_*\nbi_dim_*\n(tables SQL)" as SQL

U -> FE : Confirme la suppression du dataset
activate FE

FE -> API : frappe.call(delete_dataset, {dataset_name})
activate API

API -> PS : ensure_dataset_access(dataset_name, write=True)
activate PS
PS --> API : dataset_doc
deactivate PS

API -> CS : delete_dataset_cascade(dataset_name)
activate CS

group 1. Suppression des tableaux de bord associés
  CS -> DBD : frappe.get_all("BI Dashboard",\nfilters={dataset: name})
  DBD --> CS : dashboards[]
  loop pour chaque dashboard
    CS -> CS : delete_dashboard_cascade(dashboard_name)
    note right of CS : Supprime analyses IA\nfavoris → dashboard
  end
end

group 2. Suppression des favoris directs du dataset
  CS -> DBD : frappe.get_all("BI Favorite",\nreference_doctype="BI Dataset")
  CS -> DBD : frappe.delete_doc() x N
end

group 3. Suppression des tables SQL analytiques
  CS -> WH : drop_dataset_tables(dataset_doc)
  activate WH
  WH -> SQL : DROP TABLE IF EXISTS bi_raw_<token>
  WH -> SQL : DROP TABLE IF EXISTS bi_clean_<token>
  WH -> SQL : DROP TABLE IF EXISTS bi_fact_<token>
  WH -> SQL : DROP TABLE IF EXISTS bi_dim_*_<token>
  SQL --> WH : OK
  WH --> CS : OK
  deactivate WH
end

group 4. Suppression des documents de métadonnées
  CS -> KD : DELETE BIKPIDefinition, BIChartDefinition\nBIWarehouseModel, BIFactTable, BIDimensionTable
  KD --> CS : OK
end

group 5. Suppression du document principal
  CS -> DS : frappe.delete_doc("BI Dataset", name, force=True)
  DS --> CS : OK
end

CS --> API : OK
deactivate CS

API --> FE : {success: true}
deactivate API

FE --> U : Redirige vers la liste des datasets
deactivate FE

@enduml
```

---

### 3.2 Gestion des tableaux de bord

---

#### 3.2.1 — Créer un tableau de bord

```plantuml
@startuml SD_07_Create_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-07 : Créer un tableau de bord (User Created)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDataset" as DS
database "BIDashboard\nBIDashboardWidget" as DBD

U -> FE : Saisit nom, sélectionne dataset,\najoute et configure les widgets,\npuis sauvegarde
activate FE

FE -> API : frappe.call(create_dashboard,\n{dataset_name, dashboard_name,\ndescription, widgets_json,\nfilters_json, layout_json})
activate API

API -> PS : ensure_authenticated()
activate PS
PS --> API : OK (ou PermissionError)
deactivate PS

alt Nom vide
  API --> FE : {error: "Le nom est obligatoire"}
  FE --> U : Affiche erreur de validation
else Dataset non sélectionné
  API --> FE : {error: "Sélectionnez un dataset"}
  FE --> U : Affiche erreur de validation
else Paramètres valides
  API -> DS : frappe.get_doc("BI Dataset", dataset_name)
  DS --> API : dataset_doc

  API -> DBD : frappe.new_doc("BI Dashboard")\ndashboard_name = …\ndataset = dataset_name\ndashboard_type = "User Created"\nwidgets_json, filters_json, layout_json\ndoc.save()
  DBD --> API : dashboard_doc

  API --> FE : {dashboard, route}
  deactivate API

  FE --> U : Redirige vers la vue du tableau de bord
end
deactivate FE

@enduml
```

---

#### 3.2.2 — Consulter un tableau de bord (rendu des widgets)

```plantuml
@startuml SD_08_View_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-08 : Consulter un tableau de bord (rendu en temps réel)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "QueryService\n(query.py)" as QS
database "BIDashboard\nBIDashboardWidget" as DBD
database "BIDataset\nBIDatasetColumn" as DS
database "BIAIAnalysis" as AI
database "bi_clean_*\n(table SQL)" as SQL

U -> FE : Sélectionne un tableau de bord
activate FE

FE -> API : frappe.call(get_dashboard_detail,\n{dashboard_name})
activate API

API -> PS : ensure_dashboard_access(dashboard_name)
activate PS
PS -> DBD : frappe.get_doc("BI Dashboard", name)
DBD --> PS : dashboard_doc
PS --> API : dashboard_doc (ou PermissionError)
deactivate PS

API -> DS : frappe.get_doc("BI Dataset", dashboard.dataset)
DS --> API : dataset_doc + columns[]

note right of API : Parcourt widgets_json\npour chaque widget visible

loop pour chaque widget (visible = true)
  alt widget_type == "KPI"
    API -> QS : get_kpi_value(dataset_doc, widget)
    activate QS
    QS -> SQL : SELECT SUM/AVG/COUNT(value_field)\nFROM bi_clean_<token>\nWHERE filters…
    SQL --> QS : value
    QS --> API : {value}
    deactivate QS

  else widget_type == "Chart" (non histogramme)
    API -> QS : get_chart_data(dataset_doc, widget)
    activate QS
    QS -> SQL : SELECT category_field,\nSUM/AVG(value_field)\nFROM bi_clean_<token>\nGROUP BY category_field\nORDER BY … LIMIT top_n
    SQL --> QS : {labels[], values[]}
    QS --> API : {labels, values}
    deactivate QS

  else widget_type == "Chart" (histogramme)
    API -> QS : get_histogram_data(dataset_doc, widget)
    activate QS
    QS -> SQL : SELECT MIN, MAX, COUNT(value_field)\nFROM bi_clean_<token>
    SQL --> QS : statistiques
    note right of QS : bucket_count = sqrt(n) ∈ [4,10]
    QS --> API : {labels[], values[]}
    deactivate QS

  else widget_type == "Table"
    API -> QS : get_clean_rows(dataset_doc, …)
    activate QS
    QS -> SQL : SELECT * FROM bi_clean_<token>\nLIMIT page_length OFFSET start
    SQL --> QS : rows[]
    QS --> API : {columns, rows, total}
    deactivate QS
  end
end

API -> AI : frappe.get_last_doc("BI AI Analysis",\nfilters={dashboard: name})
AI --> API : latest_analysis (si existe)

API --> FE : {dashboard, dataset, columns,\nwidgets (avec données calculées),\nlatest_analysis, is_favorite}
deactivate API

FE --> U : Rend les graphiques (Chart.js),\naffiche valeurs KPI et tableau de données
deactivate FE

@enduml
```

---

#### 3.2.3 — Modifier un tableau de bord

```plantuml
@startuml SD_09_Update_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-09 : Modifier un tableau de bord

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDashboard\nBIDashboardWidget" as DBD

U -> FE : Clique sur « Modifier » puis\nsauvegarde les changements
activate FE

FE -> API : frappe.call(update_dashboard,\n{dashboard_name, dashboard_title,\ndescription, widgets_json,\nfilters_json, layout_json})
activate API

API -> PS : ensure_dashboard_access(dashboard_name, write=True)
activate PS
PS -> DBD : frappe.get_doc("BI Dashboard", name)
DBD --> PS : dashboard_doc
PS --> API : dashboard_doc (ou PermissionError)
deactivate PS

alt Dashboard de type "System Suggested"
  API --> FE : {error: "Non modifiable directement"}
  FE --> U : Propose de créer une copie
else Dashboard de type "User Created"
  API -> DBD : dashboard_doc.dashboard_name = new_title\ndashboard_doc.widgets_json = …\ndashboard_doc.filters_json = …\ndashboard_doc.layout_json = …\ndashboard_doc.save()
  DBD --> API : {dashboard}

  API --> FE : {dashboard}
  deactivate API

  FE --> U : Rafraîchit la vue du dashboard
end
deactivate FE

@enduml
```

---

#### 3.2.4 — Renommer un tableau de bord

```plantuml
@startuml SD_10_Rename_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-10 : Renommer un tableau de bord

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDashboard" as DBD

U -> FE : Saisit le nouveau nom et confirme
activate FE

FE -> API : frappe.call(rename_dashboard,\n{dashboard_name, new_name})
activate API

API -> PS : ensure_dashboard_access(dashboard_name, write=True)
activate PS
PS --> API : dashboard_doc
deactivate PS

alt Nouveau nom vide
  API --> FE : {error: "Le nom est obligatoire"}
  FE --> U : Affiche erreur de validation
else Nom valide
  API -> DBD : dashboard_doc.dashboard_name = new_name\ndashboard_doc.save()
  DBD --> API : {dashboard, dashboard_name}

  API --> FE : {dashboard, dashboard_name}
  deactivate API

  FE --> U : Met à jour l'affichage
end
deactivate FE

@enduml
```

---

#### 3.2.5 — Exporter un tableau de bord en image PNG

```plantuml
@startuml SD_11_Export_Dashboard_PNG
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-11 : Exporter un tableau de bord en image PNG

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "ExportService\n(export.py)" as ES
entity "PermissionService\n(permissions.py)" as PS
database "BIDashboard" as DBD
database "File\n(Frappe)" as FileDB

U -> FE : Clique sur « Exporter en PNG »
activate FE

note right of FE : Le navigateur utilise\nhtml2canvas (Canvas API)\npour capturer le rendu HTML

FE -> FE : html2canvas(dashboardElement)\n→ canvas.toDataURL("image/png")
FE -> FE : image_data = "data:image/png;base64,…"

alt Capture canvas échouée
  FE --> U : Affiche message d'erreur
else Capture réussie
  FE -> API : frappe.call(export_dashboard_png,\n{dashboard_name, image_data})
  activate API

  API -> ES : save_dashboard_png(dashboard_name, image_data)
  activate ES

  ES -> PS : ensure_dashboard_access(dashboard_name)
  activate PS
  PS -> DBD : frappe.get_doc("BI Dashboard", name)
  DBD --> PS : dashboard_doc
  PS --> ES : OK
  deactivate PS

  note right of ES : Valide le préfixe "data:image/png;base64,"\nDécode le base64
  ES -> FileDB : frappe.new_doc("File")\nfile_name = "dashboard_export.png"\ncontent = decoded_bytes\nprivate = 1\ndoc.save()
  FileDB --> ES : {file_url, file_name}

  ES --> API : {file_url, file_name}
  deactivate ES

  API --> FE : {file_url, file_name}
  deactivate API

  FE --> U : Déclenche le téléchargement du .png
end
deactivate FE

@enduml
```

---

#### 3.2.6 — Supprimer un tableau de bord

```plantuml
@startuml SD_12_Delete_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-12 : Supprimer un tableau de bord (cascade)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "CleanupService\n(cleanup.py)" as CS
database "BIAIAnalysis" as AI
database "BIFavorite" as FAV
database "BIDashboard\nBIDashboardWidget" as DBD
database "BIDataset" as DS

U -> FE : Confirme la suppression du dashboard
activate FE

FE -> API : frappe.call(delete_dashboard, {dashboard_name})
activate API

API -> PS : ensure_dashboard_access(dashboard_name, write=True)
activate PS
PS --> API : dashboard_doc
deactivate PS

API -> CS : delete_dashboard_cascade(dashboard_name)
activate CS

CS -> AI : frappe.get_all("BI AI Analysis",\nfilters={dashboard: name})
AI --> CS : analyses[]

loop pour chaque analyse IA
  CS -> CS : delete_ai_analysis_cascade(analysis_name)
  note right of CS : Supprime favoris → analyse\npuis supprime BIAIAnalysis
end

CS -> FAV : DELETE BIFavorite WHERE\nreference_doctype = "BI Dashboard"\nreference_name = dashboard_name

CS -> DS : dataset_doc.suggested_dashboard = None\ndataset_doc.save() (si était suggéré)

CS -> DBD : frappe.delete_doc("BI Dashboard", name,\nforce=True)
DBD --> CS : OK

CS --> API : OK
deactivate CS

API --> FE : {success: true}
deactivate API

FE --> U : Redirige vers la liste des dashboards
deactivate FE

@enduml
```

---

### 3.3 Gestion des widgets

---

#### 3.3.1 — Ajouter et configurer un widget

```plantuml
@startuml SD_13_Add_Configure_Widget
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-13 : Ajouter et configurer un widget (Dashboard Builder)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)\nDashboard Builder" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "QueryService\n(query.py)" as QS
database "bi_clean_*\n(table SQL)" as SQL

note over FE : Toutes les opérations ci-dessous\nsont en mémoire locale\navant la sauvegarde finale

U -> FE : Clique sur « Ajouter un widget »
activate FE

FE --> U : Affiche le sélecteur de type :\nKPI Card, Bar, Line, Pie, Donut,\nHistogramme, Jauge, Combiné, Tableau, Texte

U -> FE : Sélectionne un type de widget
FE -> FE : Ajoute un widget vide\n(configuration par défaut) en mémoire
FE --> U : Affiche formulaire de paramétrage contextuel

alt Type KPI Card
  U -> FE : Choisit colonne source (numérique),\ntype de calcul (Total/Moyenne/Min/Max/Nombre),\nformat d'affichage
  FE -> API : frappe.call(get_chart_data,\n{dataset_name, widget_json})
  activate API
  API -> QS : get_kpi_value(dataset_doc, widget)
  activate QS
  QS -> SQL : SELECT SUM/AVG(value_field)\nFROM bi_clean_<token>
  SQL --> QS : value
  QS --> API : value
  deactivate QS
  API --> FE : {value}
  deactivate API
  FE --> U : Affiche aperçu de la valeur KPI

else Type Graphique (Bar/Line/Pie/Donut)
  U -> FE : Choisit champ catégorie (axe X),\nchamp valeur (axe Y), top N, calcul
  FE -> API : frappe.call(get_chart_data,\n{dataset_name, widget_json})
  activate API
  API -> QS : get_chart_data(dataset_doc, widget)
  activate QS
  QS -> SQL : SELECT category, AGG(value)\nFROM bi_clean_<token>\nGROUP BY category\nORDER BY … LIMIT top_n
  SQL --> QS : {labels, values}
  QS --> API : {labels, values}
  deactivate QS
  API --> FE : {labels, values}
  deactivate API
  FE --> U : Rafraîchit l'aperçu du graphique (Chart.js)

else Type Texte
  U -> FE : Saisit le contenu textuel libre
  FE --> U : Affiche aperçu du texte
end

U -> FE : Valide la configuration du widget
FE -> FE : Met à jour widgets_json en mémoire
FE --> U : Widget mis à jour dans la zone d'édition

deactivate FE

@enduml
```

---

#### 3.3.2 — Appliquer un filtre à un widget

```plantuml
@startuml SD_14_Filter_Widget
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-14 : Appliquer un filtre à un widget

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "QueryService\n(query.py)" as QS
database "bi_clean_*\n(table SQL)" as SQL

U -> FE : Ouvre le panneau de filtres\nd'un widget ou du dashboard global
activate FE
FE --> U : Affiche les colonnes filtrables\ndu dataset source

U -> FE : Sélectionne colonne, opérateur\net valeur de filtre

FE -> API : frappe.call(get_chart_data,\n{dataset_name, widget_json_with_filters})
activate API

API -> QS : get_kpi_value() ou get_chart_data()\n(widget enrichi des filtres)
activate QS

QS -> SQL : SELECT … FROM bi_clean_<token>\nWHERE colonne OPÉRATEUR valeur\nGROUP BY … (si chart)
SQL --> QS : résultats filtrés
QS --> API : {labels, values} ou {value}
deactivate QS

API --> FE : données filtrées
deactivate API

FE -> FE : Met à jour filters_json en mémoire
FE --> U : Rafraîchit le widget avec les données filtrées

note over FE : La configuration filters_json est\npersistée via save_widget_config()\nlors de la sauvegarde du dashboard

deactivate FE

@enduml
```

---

#### 3.3.3 — Supprimer un widget et sauvegarder la configuration

```plantuml
@startuml SD_15_Delete_Widget_Save
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-15 : Supprimer un widget et sauvegarder la configuration

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)\nDashboard Builder" as FE
control "DashboardAPI\n(dashboard.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDashboard\nBIDashboardWidget" as DBD

U -> FE : Clique sur « Supprimer » sur un widget
activate FE
FE -> FE : Retire le widget de widgets_json en mémoire
FE --> U : Widget retiré de l'interface visuellement

U -> FE : Clique sur « Sauvegarder »

FE -> API : frappe.call(save_widget_config,\n{dashboard_name, widgets_json})
activate API

API -> PS : ensure_dashboard_access(dashboard_name, write=True)
activate PS
PS --> API : dashboard_doc
deactivate PS

API -> DBD : dashboard_doc.widgets_json = new_widgets_json\ndashboard_doc.save()
DBD --> API : OK

API --> FE : {success: true}
deactivate API

FE --> U : Confirmation de sauvegarde
deactivate FE

@enduml
```

---

### 3.4 Analyse des données avec l'IA

---

#### 3.4.1 — Déclencher une analyse IA (Cohere)

```plantuml
@startuml SD_16_Analyze_Dashboard_AI
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-16 : Déclencher une analyse IA (Cohere)

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "AIAnalysisAPI\n(ai.py)" as API
entity "CohereService\n(cohere_service.py)" as CS
entity "PermissionService\n(permissions.py)" as PS
entity "QueryService\n(query.py)" as QS
database "BIDashboard\nBIDashboardWidget" as DBD
database "bi_clean_*\n(table SQL)" as SQL
database "BIAIAnalysis" as AI
participant "API Cohere\n(command-a-03-2025)" as COH

U -> FE : Clique sur « Analyser avec l'IA »
activate FE

FE -> API : frappe.call(analyze_dashboard,\n{dashboard_name})
activate API

API -> CS : analyze_dashboard_with_cohere(dashboard_name)
activate CS

CS -> PS : ensure_dashboard_access(dashboard_name)
activate PS
PS -> DBD : frappe.get_doc("BI Dashboard", name)
DBD --> PS : dashboard_doc
PS --> CS : dashboard_doc
deactivate PS

alt Aucun widget visible
  CS --> API : {error: "Aucun widget actif"}
  API --> FE : {error}
  FE --> U : Affiche message d'avertissement
else Dashboard contient des widgets
  CS -> CS : build_dashboard_summary(dashboard)
  note right of CS : Collecte toutes les valeurs KPI\net données de graphiques via QueryService

  CS -> QS : get_kpi_value() pour chaque widget KPI
  activate QS
  QS -> SQL : SELECT AGG(field) FROM bi_clean_<token>
  SQL --> QS : values
  QS --> CS : kpi_values[]
  deactivate QS

  CS -> QS : get_chart_data() pour chaque widget graphique
  activate QS
  QS -> SQL : SELECT cat, AGG(val) … GROUP BY cat
  SQL --> QS : chart_data[]
  QS --> CS : chart_data[]
  deactivate QS

  CS -> CS : get_cohere_api_key()
  note right of CS : Vérifie env COHERE_API_KEY\nou frappe.conf

  alt Clé API manquante
    CS --> API : {error: "Clé API Cohere non configurée"}
    API --> FE : {error}
    FE --> U : Affiche erreur de configuration
  else Clé disponible
    CS -> CS : build_prompt(dashboard_summary)
    note right of CS : Prompt JSON structuré en français\ndemandant sections précises

    CS -> COH : POST api.cohere.com/v2/chat\n{model, messages, temperature: 0.2}
    activate COH

    alt Erreur réseau / timeout (60s)
      COH --> CS : Exception réseau
      CS --> API : {error: "Erreur API Cohere"}
      API --> FE : {error}
      FE --> U : Affiche message d'erreur
    else Réponse reçue
      COH --> CS : response_text (JSON markdown)
      deactivate COH

      CS -> CS : parse_response(response_text)
      note right of CS : Extrait JSON des backticks\nou utilise template de repli

      CS -> AI : frappe.new_doc("BI AI Analysis")\nanalysis_name, dashboard, dataset\nsummary_short, summary_detailed\nkpi_interpretation, chart_interpretation\ntrends, anomalies, recommendations\nsuggested_kpis, suggested_charts\nconclusion, confidence_level\nresponse_json\ndoc.save()
      AI --> CS : analysis_doc

      CS --> API : analysis_doc
      deactivate CS

      API --> FE : analysis (toutes sections)
      deactivate API

      FE --> U : Affiche l'analyse IA complète
    end
  end
end
deactivate FE

@enduml
```

---

#### 3.4.2 — Consulter une analyse IA

```plantuml
@startuml SD_17_View_AI_Analysis
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-17 : Consulter une analyse IA

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "AIAnalysisAPI\n(ai.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIAIAnalysis" as AI
database "BIDashboard\nBIDataset" as DBD

U -> FE : Navigue vers la section\n« Analyses IA » et sélectionne une analyse
activate FE

FE -> API : frappe.call(get_ai_analysis_detail,\n{analysis_name})
activate API

API -> PS : ensure_ai_analysis_access(analysis_name)
activate PS
PS -> AI : frappe.get_doc("BI AI Analysis", name)
AI --> PS : analysis_doc
PS --> API : analysis_doc (ou PermissionError)
deactivate PS

API -> DBD : frappe.get_doc("BI Dashboard", analysis.dashboard)
DBD --> API : dashboard_name

API -> DBD : frappe.get_doc("BI Dataset", analysis.dataset)
DBD --> API : dataset_name

API --> FE : {analysis, dashboard_name, dataset_name, is_favorite}
deactivate API

FE --> U : Affiche toutes les sections :\nRésumé court/détaillé, KPIs, Graphiques,\nTendances, Anomalies, Recommandations,\nKPIs/Graphiques suggérés, Conclusion,\nNiveau de confiance
deactivate FE

@enduml
```

---

#### 3.4.3 — Régénérer une analyse IA

```plantuml
@startuml SD_18_Regenerate_AI_Analysis
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-18 : Régénérer une analyse IA

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "AIAnalysisAPI\n(ai.py)" as API
entity "CohereService\n(cohere_service.py)" as CS
entity "PermissionService\n(permissions.py)" as PS
database "BIAIAnalysis" as AI
participant "API Cohere" as COH

U -> FE : Clique sur « Régénérer »\ndepuis la page de détail d'une analyse
activate FE

FE -> API : frappe.call(regenerate_ai_analysis,\n{analysis_name})
activate API

API -> PS : ensure_ai_analysis_access(analysis_name, write=True)
activate PS
PS -> AI : frappe.get_doc("BI AI Analysis", name)
AI --> PS : analysis_doc
PS --> API : analysis_doc
deactivate PS

note right of API : Récupère le dashboard_name\ndepuis analysis_doc.dashboard

API -> CS : analyze_dashboard_with_cohere(dashboard_name)
activate CS

note right of CS : Même pipeline que SD-16 :\nbuild_summary → build_prompt\n→ call_cohere → parse_response

CS -> COH : POST api.cohere.com/v2/chat
COH --> CS : new_response

CS -> AI : analysis_doc.summary_short = …\nanalysis_doc.kpi_interpretation = …\n… (toutes les sections) …\nanalysis_doc.save()
AI --> CS : OK

CS --> API : analysis_doc (mise à jour)
deactivate CS

API --> FE : analysis mise à jour
deactivate API

FE --> U : Affiche l'analyse actualisée
deactivate FE

@enduml
```

---

#### 3.4.4 — Renommer et supprimer une analyse IA

```plantuml
@startuml SD_19_Rename_Delete_AI_Analysis
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-19 : Renommer / Supprimer une analyse IA

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "AIAnalysisAPI\n(ai.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "CleanupService\n(cleanup.py)" as CS
database "BIAIAnalysis" as AI
database "BIFavorite" as FAV

group Renommer une analyse IA
  U -> FE : Saisit le nouveau nom et confirme
  activate FE
  FE -> API : frappe.call(rename_ai_analysis,\n{analysis_name, new_name})
  activate API
  API -> PS : ensure_ai_analysis_access(analysis_name, write=True)
  activate PS
  PS --> API : analysis_doc
  deactivate PS
  API -> AI : analysis_doc.analysis_name = new_name\nanalysis_doc.save()
  AI --> API : OK
  API --> FE : {success: true}
  deactivate API
  FE --> U : Affiche le nouveau nom
  deactivate FE
end

group Supprimer une analyse IA
  U -> FE : Confirme la suppression
  activate FE
  FE -> API : frappe.call(delete_ai_analysis,\n{analysis_name})
  activate API
  API -> PS : ensure_ai_analysis_access(analysis_name, write=True)
  activate PS
  PS --> API : analysis_doc
  deactivate PS
  API -> CS : delete_ai_analysis_cascade(analysis_name)
  activate CS
  CS -> FAV : DELETE BIFavorite WHERE\nreference_doctype = "BI AI Analysis"\nreference_name = analysis_name
  FAV --> CS : OK
  CS -> AI : frappe.delete_doc("BI AI Analysis", name, force=True)
  AI --> CS : OK
  CS --> API : OK
  deactivate CS
  API --> FE : {success: true}
  deactivate API
  FE --> U : Redirige vers la liste des analyses
  deactivate FE
end

@enduml
```

---

### 3.5 Gestion des favoris

---

#### 3.5.1 — Ajouter ou retirer un favori

```plantuml
@startuml SD_20_Toggle_Favorite
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-20 : Basculer le statut favori d'une ressource

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "FavoritesAPI\n(favorites.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIFavorite" as FAV

U -> FE : Clique sur l'icône ☆ / ★ d'une ressource
activate FE

FE -> API : frappe.call(toggle_favorite,\n{reference_doctype, reference_name})
activate API

API -> PS : ensure_authenticated()
activate PS
PS --> API : user (ou PermissionError)
deactivate PS

API -> FAV : frappe.get_all("BI Favorite",\nfilters={user: current_user,\nreference_doctype: …,\nreference_name: …})
FAV --> API : existing_favorites[]

alt Favori inexistant → Création
  API -> FAV : frappe.new_doc("BI Favorite")\nuser = current_user\nreference_doctype = …\nreference_name = …\nlabel = resource_name\nfavorited_at = now()\ndoc.save()
  FAV --> API : favorite_doc
  API --> FE : {is_favorite: true}

else Favori existant → Suppression
  API -> FAV : frappe.delete_doc("BI Favorite", name)
  FAV --> API : OK
  API --> FE : {is_favorite: false}
end

deactivate API

FE --> U : Met à jour l'icône ☆ / ★
deactivate FE

@enduml
```

---

#### 3.5.2 — Consulter les favoris

```plantuml
@startuml SD_21_Get_Favorites
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-21 : Consulter la liste des favoris

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "FavoritesAPI\n(favorites.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIFavorite" as FAV
database "BIDataset\nBIDashboard\nBIAIAnalysis" as RES

U -> FE : Navigue vers la section « Favoris »
activate FE

FE -> API : frappe.call(get_favorites)
activate API

API -> PS : ensure_authenticated()
activate PS
PS --> API : user
deactivate PS

API -> FAV : frappe.get_all("BI Favorite",\nfilters={user: current_user},\norder_by="favorited_at DESC")
FAV --> API : favorites[]

loop pour chaque favori
  API -> RES : frappe.get_doc(reference_doctype, reference_name)
  RES --> API : resource_doc (name, owner, metadata)
end

API --> FE : [{name, reference_doctype, reference_name,\nlabel, route, reference_owner,\nsize_value, size_label}]
deactivate API

alt Liste vide
  FE --> U : Affiche message :\n« Aucun favori pour le moment »
else Liste non vide
  FE --> U : Affiche la liste groupée par type :\nJeux de données / Tableaux de bord / Analyses IA
end
deactivate FE

@enduml
```

---

### 3.6 Administration de la plateforme

---

#### 3.6.1 — Consulter le tableau de bord administrateur

```plantuml
@startuml SD_22_Admin_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-22 : Consulter le tableau de bord administrateur

actor "Administrateur" as ADM
boundary "Frontend\n(BIStudioApp)" as FE
control "AdminAPI\n(admin.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIDataset\nBIDashboard\nBIAIAnalysis\nBIImportJob" as DB

ADM -> FE : Navigue vers la section « Admin »
activate FE

FE -> API : frappe.call(get_admin_dashboard_summary)
activate API

API -> PS : ensure_admin()
activate PS
note right of PS : Vérifie rôle "Administrator"\nou "System Manager"
PS --> API : OK (ou PermissionError)
deactivate PS

alt Accès refusé (non-admin)
  API --> FE : {error: "Accès non autorisé"}
  FE --> ADM : Affiche erreur 403
else Accès accordé
  API -> DB : COUNT("BI Dataset") → total_datasets
  API -> DB : COUNT("BI Dashboard") → total_dashboards
  API -> DB : COUNT("BI AI Analysis") → total_ai_analyses

  API -> DB : SELECT generated_by, COUNT(*) AS cnt\nFROM `tabBI AI Analysis`\nGROUP BY generated_by\nORDER BY cnt DESC LIMIT 1
  DB --> API : top_ai_user

  API -> DB : SELECT DATE(started_at), COUNT(*)\nFROM `tabBI Import Job`\nGROUP BY DATE(started_at)
  DB --> API : imports_over_time[]

  API -> DB : COUNT distinct dataset used in dashboards\nvs total datasets
  DB --> API : dataset_usage_rate

  API --> FE : {total_datasets, total_dashboards,\ntotal_ai_analyses, top_ai_user,\nimports_over_time, dataset_usage_rate}
  deactivate API

  FE --> ADM : Affiche statistiques globales,\ngraphique imports (ligne),\ntaux utilisation datasets (donut),\nUtilisateur top IA
end
deactivate FE

@enduml
```

---

#### 3.6.2 — Gérer toutes les ressources (Admin)

```plantuml
@startuml SD_23_Admin_Manage_Resources
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-23 : Gérer toutes les ressources (Admin)

actor "Administrateur" as ADM
boundary "Frontend\n(BIStudioApp)" as FE
control "AdminAPI\n(admin.py)" as API
entity "PermissionService\n(permissions.py)" as PS
entity "CleanupService\n(cleanup.py)" as CS
database "BIDataset\nBIDashboard\nBIAIAnalysis" as DB

group Consulter toutes les ressources
  ADM -> FE : Navigue vers sous-section\n"Datasets" / "Dashboards" / "Analyses IA"
  activate FE
  FE -> API : frappe.call(get_all_datasets)\nou get_all_dashboards()\nou get_all_ai_analyses()
  activate API
  API -> PS : ensure_admin()
  activate PS
  PS --> API : OK
  deactivate PS
  note right of API : Aucun filtre owner =\ntous les utilisateurs
  API -> DB : frappe.get_all(doctype,\norder_by="creation DESC")
  DB --> API : toutes_resources[]
  API --> FE : [{name, owner, created, …}]
  deactivate API
  FE --> ADM : Affiche liste complète\ntoutes propriétaires confondus
  deactivate FE
end

group Supprimer une ressource (Admin)
  ADM -> FE : Clique sur « Supprimer » sur une ressource
  activate FE
  FE -> API : frappe.call(admin_delete_dataset)\nou admin_delete_dashboard()\nou admin_delete_ai_analysis()
  activate API
  API -> PS : ensure_admin()
  activate PS
  PS --> API : OK
  deactivate PS
  API -> CS : delete_dataset_cascade()\nou delete_dashboard_cascade()\nou delete_ai_analysis_cascade()
  activate CS
  note right of CS : Même logique cascade\nque pour l'utilisateur standard
  CS --> API : OK
  deactivate CS
  API --> FE : {success: true}
  deactivate API
  FE --> ADM : Rafraîchit la liste
  deactivate FE
end

@enduml
```

---

#### 3.6.3 — Consulter les importations récentes

```plantuml
@startuml SD_24_Admin_Recent_Imports
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333

title SD-24 : Consulter les importations récentes (Audit)

actor "Administrateur" as ADM
boundary "Frontend\n(BIStudioApp)" as FE
control "AdminAPI\n(admin.py)" as API
entity "PermissionService\n(permissions.py)" as PS
database "BIImportJob" as IJ

ADM -> FE : Accède à la section\n« Imports récents » du panneau admin
activate FE

FE -> API : frappe.call(get_recent_imports, {limit: 50})
activate API

API -> PS : ensure_admin()
activate PS
PS --> API : OK
deactivate PS

API -> IJ : frappe.get_all("BI Import Job",\norder_by="started_at DESC",\nlimit=50,\nfields=[dataset, imported_by, status,\nstarted_at, finished_at,\nrow_count, column_count, error_message])
IJ --> API : import_jobs[]

API --> FE : [{dataset, imported_by, status,\nstarted_at, finished_at, row_count,\ncolumn_count, error_message}]
deactivate API

FE --> ADM : Affiche le tableau d'audit :\nDataset / Utilisateur / Statut\n(Success / Failed) / Dates /\nNb lignes / Message d'erreur
deactivate FE

@enduml
```

---

#### 3.6.4 — Dashboard suggéré automatique (post-import)

```plantuml
@startuml SD_25_Suggested_Dashboard
skinparam sequenceMessageAlign center
skinparam ParticipantPadding 10
skinparam ArrowColor #333333
skinparam NoteBackgroundColor #FFFFEE

title SD-25 : Régénérer le tableau de bord suggéré depuis DatasetAPI

actor "Utilisateur" as U
boundary "Frontend\n(BIStudioApp)" as FE
control "DatasetAPI\n(dataset.py)" as API
entity "SuggestionEngine\n(suggestion_engine.py)" as SE
entity "PermissionService\n(permissions.py)" as PS
entity "QueryService\n(query.py)" as QS
database "BIDataset\nBIDatasetColumn" as DS
database "BIKPIDefinition\nBIChartDefinition" as KD
database "BIDashboard\nBIDashboardWidget" as DBD
database "bi_clean_*\n(table SQL)" as SQL

U -> FE : Clique sur « Générer dashboard suggéré »\ndepuis la page de détail du dataset
activate FE

FE -> API : frappe.call(get_suggested_dashboard,\n{dataset_name})
activate API

API -> PS : ensure_dataset_access(dataset_name)
activate PS
PS -> DS : frappe.get_doc("BI Dataset", name)
DS --> PS : dataset_doc
PS --> API : dataset_doc
deactivate PS

API -> SE : clear_generated_definitions(dataset_name)
activate SE
SE -> KD : DELETE BIKPIDefinition\nDELETE BIChartDefinition\n(pour ce dataset)
KD --> SE : OK
deactivate SE

API -> DS : frappe.get_all("BI Dataset Column",\nfilters={parent: dataset_name})
DS --> API : column_profiles[]

API -> SE : generate_definitions(dataset_doc, profiles)
activate SE

loop pour chaque colonne numérique (max 5)
  SE -> QS : get_kpi_value(dataset_doc, kpi_widget)
  activate QS
  QS -> SQL : SELECT SUM(colonne) FROM bi_clean_<token>
  SQL --> QS : value
  QS --> SE : value
  deactivate QS
  SE -> KD : frappe.new_doc("BI KPI Definition").save()
end

SE -> KD : Crée BIChartDefinition (Line, Bar, Donut, Histogram…)
KD --> SE : chart_docs[]
SE --> API : (kpis[], charts[])
deactivate SE

API -> SE : generate_suggested_dashboard(dataset_doc, import_job=None)
activate SE
note right of SE : Construit widgets_json,\nlayout_json depuis les définitions\ngénérées ci-dessus
SE -> DBD : frappe.new_doc("BI Dashboard")\nis_system_suggested = 1\ndashboard_type = "System Suggested"\ndoc.save()
DBD --> SE : dashboard_doc
SE --> API : dashboard_doc
deactivate SE

API --> FE : {dashboard, route}
deactivate API

FE --> U : Affiche le tableau de bord suggéré
deactivate FE

@enduml
```

---

## 4. Récapitulatif des diagrammes

| # | Diagramme | Acteur | Contrôleur | Services impliqués |
|---|-----------|--------|------------|-------------------|
| SD-01 | Prévisualiser un fichier Excel | Utilisateur | DatasetAPI | ETLService |
| SD-02 | Importer un jeu de données | Utilisateur | DatasetAPI | ETLService, WarehouseService, SuggestionEngine |
| SD-03 | Consulter un jeu de données | Utilisateur | DatasetAPI | PermissionService, QueryService |
| SD-04 | Renommer un jeu de données | Utilisateur | DatasetAPI | PermissionService |
| SD-05 | Exporter un jeu de données | Utilisateur | DatasetAPI | ExportService, PermissionService |
| SD-06 | Supprimer un jeu de données | Utilisateur / Admin | DatasetAPI | CleanupService, WarehouseService, PermissionService |
| SD-07 | Créer un tableau de bord | Utilisateur | DashboardAPI | PermissionService |
| SD-08 | Consulter un tableau de bord | Utilisateur | DashboardAPI | PermissionService, QueryService |
| SD-09 | Modifier un tableau de bord | Utilisateur | DashboardAPI | PermissionService |
| SD-10 | Renommer un tableau de bord | Utilisateur | DashboardAPI | PermissionService |
| SD-11 | Exporter un tableau de bord en PNG | Utilisateur | DashboardAPI | ExportService, PermissionService |
| SD-12 | Supprimer un tableau de bord | Utilisateur / Admin | DashboardAPI | CleanupService, PermissionService |
| SD-13 | Ajouter et configurer un widget | Utilisateur | DashboardAPI | QueryService |
| SD-14 | Appliquer un filtre à un widget | Utilisateur | DashboardAPI | QueryService |
| SD-15 | Supprimer un widget et sauvegarder | Utilisateur | DashboardAPI | PermissionService |
| SD-16 | Déclencher une analyse IA | Utilisateur | AIAnalysisAPI | CohereService, PermissionService, QueryService |
| SD-17 | Consulter une analyse IA | Utilisateur | AIAnalysisAPI | PermissionService |
| SD-18 | Régénérer une analyse IA | Utilisateur | AIAnalysisAPI | CohereService, PermissionService |
| SD-19 | Renommer / Supprimer une analyse IA | Utilisateur / Admin | AIAnalysisAPI | CleanupService, PermissionService |
| SD-20 | Basculer le statut favori | Utilisateur | FavoritesAPI | PermissionService |
| SD-21 | Consulter les favoris | Utilisateur | FavoritesAPI | PermissionService |
| SD-22 | Tableau de bord administrateur | Administrateur | AdminAPI | PermissionService |
| SD-23 | Gérer toutes les ressources | Administrateur | AdminAPI | CleanupService, PermissionService |
| SD-24 | Consulter les importations récentes | Administrateur | AdminAPI | PermissionService |
| SD-25 | Régénérer le dashboard suggéré | Utilisateur | DatasetAPI | SuggestionEngine, PermissionService, QueryService |

---

## 5. Tables de base de données touchées par scénario

| Table / DocType | Scénarios concernés |
|-----------------|---------------------|
| **BIDataset** | SD-02, SD-03, SD-04, SD-05, SD-06, SD-07, SD-08, SD-12, SD-25 |
| **BIDatasetColumn** | SD-02, SD-03, SD-08, SD-25 |
| **BIImportJob** | SD-02, SD-24 |
| **BIDashboard** | SD-07, SD-08, SD-09, SD-10, SD-11, SD-12, SD-16, SD-17, SD-18, SD-25 |
| **BIDashboardWidget** | SD-07, SD-08, SD-09, SD-12, SD-13, SD-15, SD-25 |
| **BIKPIDefinition** | SD-02, SD-06, SD-25 |
| **BIChartDefinition** | SD-02, SD-06, SD-25 |
| **BIWarehouseModel** | SD-02, SD-06 |
| **BIFactTable** | SD-02, SD-06 |
| **BIDimensionTable** | SD-02, SD-06 |
| **BIAIAnalysis** | SD-16, SD-17, SD-18, SD-19, SD-22, SD-23 |
| **BIFavorite** | SD-20, SD-21 |
| **bi_raw_\*** | SD-02, SD-06 |
| **bi_clean_\*** | SD-02, SD-03, SD-05, SD-06, SD-08, SD-13, SD-14, SD-16, SD-25 |
| **bi_fact_\*** | SD-02, SD-06 |
| **bi_dim_\*** | SD-02, SD-06 |
| **File (Frappe)** | SD-01, SD-02, SD-05, SD-11 |