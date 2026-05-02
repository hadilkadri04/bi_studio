# Cas d'Utilisation — BI Studio

**Application :** BI Studio  
**Framework :** Frappe / ERPNext 15  
**Date de rédaction :** 01 mai 2026  
**Version :** 1.0

---

## 1. Introduction

BI Studio est une application de Business Intelligence intégrée au framework Frappe/ERPNext, conçue pour permettre aux utilisateurs d'analyser des données tabulaires issues de fichiers Excel, de générer des tableaux de bord interactifs et d'obtenir des insights automatisés grâce à l'intégration d'un modèle d'intelligence artificielle (Cohere API).

La présente documentation décrit les cas d'utilisation de l'application selon la notation UML textuelle. Elle vise à modéliser les interactions entre les acteurs du système et les fonctionnalités offertes, de manière académique, structurée et fidèle à l'implémentation réelle.

### 1.1 Acteurs du système

| Acteur | Description |
|--------|-------------|
| **Utilisateur** | Tout utilisateur authentifié sur la plateforme Frappe. Il accède exclusivement à ses propres ressources (jeux de données, tableaux de bord, analyses). |
| **Administrateur** | Utilisateur disposant du rôle `Administrator` ou `System Manager`. Il accède à l'ensemble des ressources de tous les utilisateurs et dispose de fonctionnalités de gestion globale. |
| **Système Cohere** | Acteur externe. Modèle d'IA (`command-a-03-2025`) invoqué par le serveur pour générer des analyses automatisées sur les données des tableaux de bord. |

### 1.2 Vue d'ensemble des cas d'utilisation

L'application BI Studio organise ses fonctionnalités autour de six cas d'utilisation globaux :

1. **Gérer les jeux de données** — import, consultation, modification, export et suppression de datasets.
2. **Gérer les tableaux de bord** — création, consultation, modification, export et suppression de dashboards.
3. **Gérer les widgets** — ajout, configuration, filtrage et suppression de composants visuels dans un tableau de bord.
4. **Analyser les données avec l'IA** — déclenchement, consultation, régénération et gestion des analyses générées par l'IA.
5. **Gérer les favoris** — mise en favori et consultation des ressources bookmarkées.
6. **Administrer la plateforme** — supervision globale réservée aux administrateurs.

---

## 2. Description textuelle des cas d'utilisation

---

### 2.1 Gérer les jeux de données

Cas d'utilisation global permettant à l'utilisateur de gérer l'intégralité du cycle de vie d'un jeu de données, depuis son import jusqu'à sa suppression.

---

#### 2.1.1 Importer un jeu de données

| Champ | Description |
|-------|-------------|
| **Nom** | Importer un jeu de données |
| **Acteur principal** | Utilisateur |
| **Objectif** | Charger un fichier Excel dans la plateforme, déclencher le pipeline ETL et rendre les données disponibles pour l'analyse. |

**Préconditions :**
- L'utilisateur est authentifié sur la plateforme Frappe.
- Le fichier à importer est au format `.xlsx` ou `.xls`.
- Le fichier contient au maximum 1 000 lignes de données.

**Scénario nominal :**
1. L'utilisateur navigue vers la section « Mes données » et clique sur « Importer un fichier ».
2. Le système affiche un formulaire d'upload.
3. L'utilisateur sélectionne un fichier Excel et clique sur « Prévisualiser ».
4. Le système lit le fichier, en extrait les 20 premières lignes et affiche un aperçu tabulaire avec les types de colonnes détectés.
5. L'utilisateur saisit un nom, une description (optionnelle) et des tags (optionnels), puis confirme l'import.
6. Le système déclenche le pipeline ETL :
   - Lecture et nettoyage des données (déduplication de colonnes, suppression des espaces, gestion des valeurs nulles, suppression des doublons).
   - Détection automatique des types (numérique, date, catégoriel).
   - Profilage des colonnes (nombre de valeurs distinctes, nulls, exemples).
   - Création des tables SQL : table brute (`bi_raw_*`), table propre (`bi_clean_*`), table de faits (`bi_fact_*`), tables de dimensions (`bi_dim_*`).
7. Le système crée le document `BI Dataset` avec le statut `Ready` et les métadonnées de colonnes.
8. Le système génère automatiquement des KPIs, des définitions de graphiques et un tableau de bord suggéré.
9. L'utilisateur est redirigé vers la page de détail du jeu de données.

**Scénarios alternatifs :**
- **Format invalide :** Si le fichier n'est pas au format `.xlsx` ou `.xls`, le système affiche un message d'erreur et annule l'opération.
- **Dépassement de limite :** Si le fichier contient plus de 1 000 lignes, le système rejette l'import et informe l'utilisateur de la contrainte.
- **Erreur ETL :** En cas d'échec du pipeline (données corrompues, colonnes invalides), le dataset est créé avec le statut `Failed` et le message d'erreur est enregistré dans le `BI Import Job`.
- **Nom déjà existant :** Le système génère un nom unique en suffixant un horodatage.

**Postconditions :**
- Un document `BI Dataset` est créé avec le statut `Ready`.
- Les tables SQL correspondantes existent dans la base de données.
- Un `BI Import Job` est enregistré comme trace d'audit.
- Un tableau de bord suggéré est automatiquement généré.

---

#### 2.1.2 Consulter un jeu de données

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter un jeu de données |
| **Acteur principal** | Utilisateur |
| **Objectif** | Visualiser les métadonnées, le profil des colonnes et un aperçu des données d'un jeu de données. |

**Préconditions :**
- L'utilisateur est authentifié.
- Le jeu de données existe avec le statut `Ready`.
- L'utilisateur est propriétaire du jeu de données (ou administrateur).

**Scénario nominal :**
1. L'utilisateur navigue vers la liste des jeux de données.
2. Le système affiche la liste des datasets de l'utilisateur avec leur statut, nombre de lignes/colonnes et date d'import.
3. L'utilisateur clique sur un dataset.
4. Le système affiche la page de détail : nom, description, tags, statistiques globales, profil de chaque colonne (type, valeurs distinctes, nulls, exemples) et un aperçu des premières lignes avec pagination.
5. Le système affiche également les KPIs calculés et les graphiques associés au dataset.

**Scénarios alternatifs :**
- **Dataset non trouvé :** Le système affiche un message d'erreur 404.
- **Accès refusé :** Si l'utilisateur tente d'accéder au dataset d'un autre utilisateur sans droits admin, le système retourne une erreur d'autorisation.

**Postconditions :**
- Aucune modification de l'état du système.

---

#### 2.1.3 Renommer un jeu de données

| Champ | Description |
|-------|-------------|
| **Nom** | Renommer un jeu de données |
| **Acteur principal** | Utilisateur |
| **Objectif** | Modifier le nom, la description ou les tags d'un jeu de données existant. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du dataset.
- Le dataset existe avec le statut `Ready`.

**Scénario nominal :**
1. Depuis la page de détail du dataset, l'utilisateur clique sur le bouton d'édition.
2. Le système affiche un formulaire pré-rempli avec le nom, la description et les tags actuels.
3. L'utilisateur modifie les champs souhaités et confirme.
4. Le système met à jour le document `BI Dataset` et rafraîchit l'affichage.

**Scénarios alternatifs :**
- **Nouveau nom vide :** Le système rejette la modification et affiche un message de validation.

**Postconditions :**
- Les métadonnées du dataset sont mises à jour.

---

#### 2.1.4 Exporter un jeu de données

| Champ | Description |
|-------|-------------|
| **Nom** | Exporter un jeu de données |
| **Acteur principal** | Utilisateur |
| **Objectif** | Télécharger les données nettoyées du jeu de données au format Excel (`.xlsx`). |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du dataset.
- Le dataset a le statut `Ready`.

**Scénario nominal :**
1. L'utilisateur clique sur le bouton « Exporter » depuis la page de détail du dataset.
2. Le système exécute une requête SQL sur la table propre (`bi_clean_*`), convertit le résultat en DataFrame pandas, puis génère un fichier `.xlsx` en mémoire.
3. Le système transmet le fichier au navigateur sous forme de téléchargement.

**Scénarios alternatifs :**
- **Erreur de génération :** En cas d'échec (table manquante, erreur pandas), le système affiche un message d'erreur.

**Postconditions :**
- Un fichier `.xlsx` est téléchargé par l'utilisateur. Aucune modification de l'état serveur.

---

#### 2.1.5 Supprimer un jeu de données

| Champ | Description |
|-------|-------------|
| **Nom** | Supprimer un jeu de données |
| **Acteur principal** | Utilisateur |
| **Objectif** | Supprimer définitivement un jeu de données et toutes les ressources associées. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du dataset (ou administrateur).
- Le dataset existe.

**Scénario nominal :**
1. L'utilisateur clique sur « Supprimer » depuis la page de détail ou la liste des datasets.
2. Le système affiche une confirmation.
3. L'utilisateur confirme la suppression.
4. Le système déclenche la suppression en cascade :
   - Suppression des tableaux de bord associés (et leurs analyses IA et favoris).
   - Suppression des définitions de KPIs et de graphiques.
   - Suppression du modèle d'entrepôt (`BI Warehouse Model`, `BI Fact Table`, `BI Dimension Table`).
   - Suppression des tables SQL (`bi_raw_*`, `bi_clean_*`, `bi_fact_*`, `bi_dim_*`).
   - Suppression du document `BI Dataset` et de ses colonnes enfants.
5. L'utilisateur est redirigé vers la liste des datasets.

**Scénarios alternatifs :**
- **Annulation :** L'utilisateur annule la confirmation ; aucune suppression n'est effectuée.
- **Erreur de suppression SQL :** Si une table SQL ne peut pas être supprimée, l'erreur est journalisée mais la suppression du document Frappe est quand même effectuée.

**Postconditions :**
- Le dataset et toutes ses ressources dépendantes sont supprimés.

---

### 2.2 Gérer les tableaux de bord

Cas d'utilisation global permettant à l'utilisateur de créer, visualiser, modifier, exporter et supprimer des tableaux de bord composés de widgets visuels.

---

#### 2.2.1 Créer un tableau de bord

| Champ | Description |
|-------|-------------|
| **Nom** | Créer un tableau de bord |
| **Acteur principal** | Utilisateur |
| **Objectif** | Créer un nouveau tableau de bord personnalisé à partir d'un jeu de données existant. |

**Préconditions :**
- L'utilisateur est authentifié.
- Au moins un jeu de données avec le statut `Ready` existe.

**Scénario nominal :**
1. L'utilisateur navigue vers « Créer un tableau de bord » dans le menu.
2. Le système affiche le constructeur de tableau de bord (Dashboard Builder).
3. L'utilisateur saisit un nom et sélectionne un jeu de données source.
4. L'utilisateur ajoute des widgets (KPI, graphique, tableau, texte) et les configure.
5. L'utilisateur sauvegarde le tableau de bord.
6. Le système crée un document `BI Dashboard` de type `User Created` avec les widgets et la configuration JSON.
7. Le système redirige vers la vue du tableau de bord créé.

**Scénarios alternatifs :**
- **Nom vide :** Le système rejette la sauvegarde et affiche une erreur de validation.
- **Aucun dataset sélectionné :** Le système bloque la création et demande de sélectionner un dataset.

**Postconditions :**
- Un document `BI Dashboard` de type `User Created` est créé.

---

#### 2.2.2 Consulter un tableau de bord

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter un tableau de bord |
| **Acteur principal** | Utilisateur |
| **Objectif** | Afficher un tableau de bord avec tous ses widgets et données calculées en temps réel. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord (ou administrateur).
- Le tableau de bord existe.

**Scénario nominal :**
1. L'utilisateur sélectionne un tableau de bord depuis la liste.
2. Le système charge la définition du tableau de bord (widgets, configuration, filtres).
3. Pour chaque widget visible, le système exécute les requêtes SQL d'agrégation correspondantes sur les tables de faits.
4. Le système rend les graphiques via Chart.js côté client et affiche les valeurs KPI.
5. L'utilisateur peut interagir avec les filtres pour affiner les données affichées.

**Scénarios alternatifs :**
- **Données indisponibles :** Si une table SQL est absente, le widget affiche un message d'erreur sans bloquer les autres widgets.
- **Chart.js non chargé :** Le système utilise un affichage tabulaire de repli pour les graphiques.

**Postconditions :**
- Aucune modification de l'état du système.

---

#### 2.2.3 Modifier un tableau de bord

| Champ | Description |
|-------|-------------|
| **Nom** | Modifier un tableau de bord |
| **Acteur principal** | Utilisateur |
| **Objectif** | Éditer la configuration, les widgets et la mise en page d'un tableau de bord existant. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord.
- Le tableau de bord est de type `User Created`.

**Scénario nominal :**
1. L'utilisateur clique sur « Modifier » depuis la vue du tableau de bord.
2. Le système ouvre le Dashboard Builder avec la configuration actuelle pré-chargée.
3. L'utilisateur modifie les widgets (ajout, suppression, reconfiguration).
4. L'utilisateur sauvegarde les modifications.
5. Le système met à jour le document `BI Dashboard` avec la nouvelle configuration JSON.

**Scénarios alternatifs :**
- **Tableau de bord suggéré par le système :** Les tableaux de bord de type `System Suggested` ne sont pas modifiables directement ; l'utilisateur doit en créer une copie.

**Postconditions :**
- Le document `BI Dashboard` est mis à jour avec la nouvelle configuration.

---

#### 2.2.4 Renommer un tableau de bord

| Champ | Description |
|-------|-------------|
| **Nom** | Renommer un tableau de bord |
| **Acteur principal** | Utilisateur |
| **Objectif** | Modifier le nom d'un tableau de bord existant. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord.

**Scénario nominal :**
1. Depuis la liste ou la vue du tableau de bord, l'utilisateur déclenche l'action de renommage.
2. Le système affiche un champ de saisie pré-rempli avec le nom actuel.
3. L'utilisateur saisit le nouveau nom et confirme.
4. Le système met à jour le champ `dashboard_name` du document `BI Dashboard`.

**Scénarios alternatifs :**
- **Nom vide :** Le système rejette la modification.

**Postconditions :**
- Le nom du tableau de bord est mis à jour.

---

#### 2.2.5 Exporter un tableau de bord en image

| Champ | Description |
|-------|-------------|
| **Nom** | Exporter un tableau de bord en image |
| **Acteur principal** | Utilisateur |
| **Objectif** | Générer et télécharger une capture d'écran PNG du tableau de bord. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord.
- Le tableau de bord est affiché et rendu dans le navigateur.

**Scénario nominal :**
1. L'utilisateur clique sur « Exporter en PNG ».
2. Le navigateur capture le rendu HTML/Canvas du tableau de bord et génère une image base64.
3. L'image est envoyée au serveur via l'API `export_dashboard_png`.
4. Le serveur décode l'image et la persiste comme fichier attaché.
5. Le navigateur déclenche le téléchargement du fichier `.png`.

**Scénarios alternatifs :**
- **Capture échouée :** Si la capture canvas échoue (composants non rendus), un message d'erreur est affiché.

**Postconditions :**
- Un fichier `.png` est téléchargé. L'image peut être stockée comme fichier attaché au document.

---

#### 2.2.6 Supprimer un tableau de bord

| Champ | Description |
|-------|-------------|
| **Nom** | Supprimer un tableau de bord |
| **Acteur principal** | Utilisateur |
| **Objectif** | Supprimer définitivement un tableau de bord et toutes ses ressources associées. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord (ou administrateur).

**Scénario nominal :**
1. L'utilisateur clique sur « Supprimer » et confirme l'action.
2. Le système déclenche la suppression en cascade :
   - Suppression des analyses IA associées au tableau de bord.
   - Suppression des favoris pointant vers ce tableau de bord.
   - Suppression du document `BI Dashboard` et de ses widgets enfants.
3. L'utilisateur est redirigé vers la liste des tableaux de bord.

**Postconditions :**
- Le tableau de bord et toutes ses ressources dépendantes sont supprimés.

---

### 2.3 Gérer les widgets

Cas d'utilisation global permettant à l'utilisateur de manipuler les composants visuels (widgets) au sein du constructeur de tableau de bord.

---

#### 2.3.1 Ajouter un widget

| Champ | Description |
|-------|-------------|
| **Nom** | Ajouter un widget |
| **Acteur principal** | Utilisateur |
| **Objectif** | Insérer un nouveau composant visuel dans un tableau de bord en cours de construction ou d'édition. |

**Préconditions :**
- L'utilisateur est dans le Dashboard Builder avec un dataset source sélectionné.
- Le tableau de bord est en cours de création ou d'édition.

**Scénario nominal :**
1. L'utilisateur clique sur « Ajouter un widget » dans le constructeur.
2. Le système affiche un sélecteur de type de widget : KPI Card, Graphique (Bar, Line, Pie, Donut, Histogramme, Jauge, Combiné), Tableau, Texte.
3. L'utilisateur sélectionne un type.
4. Le système ajoute un widget vide du type sélectionné avec une configuration par défaut.
5. Le widget apparaît dans la zone d'édition avec un formulaire de configuration contextuel.

**Scénarios alternatifs :**
- **Aucun dataset source :** Le système bloque l'ajout et demande de sélectionner un dataset.

**Postconditions :**
- Un widget est ajouté à la liste des widgets du tableau de bord (en mémoire, avant sauvegarde).

---

#### 2.3.2 Configurer un widget

| Champ | Description |
|-------|-------------|
| **Nom** | Configurer un widget |
| **Acteur principal** | Utilisateur |
| **Objectif** | Paramétrer les propriétés d'un widget (champs source, type d'agrégation, filtres, affichage). |

**Préconditions :**
- L'utilisateur est dans le Dashboard Builder.
- Un widget existe dans le tableau de bord.

**Scénario nominal :**
1. L'utilisateur clique sur le bouton de configuration d'un widget.
2. Le système affiche un panneau de paramétrage contextuel selon le type de widget :
   - **KPI Card :** champ source (colonne numérique), type de calcul (Total, Moyenne, Min, Max, Nombre, Nombre unique), format d'affichage.
   - **Graphique :** titre, type de graphique, champ catégorie (axe X), champ valeur (axe Y), type de calcul, top N (nombre de valeurs à afficher), champ secondaire (pour graphique combiné).
   - **Texte :** contenu textuel libre.
3. L'utilisateur renseigne les paramètres et valide.
4. Le système met à jour la configuration JSON du widget et rafraîchit l'aperçu.

**Scénarios alternatifs :**
- **Champ incompatible :** Si un champ non numérique est sélectionné pour un KPI, le système affiche un avertissement.
- **Aperçu impossible :** Si les données sont insuffisantes, l'aperçu affiche un message informatif.

**Postconditions :**
- La configuration du widget est mise à jour dans la représentation interne du tableau de bord.

---

#### 2.3.3 Appliquer un filtre à un widget

| Champ | Description |
|-------|-------------|
| **Nom** | Appliquer un filtre à un widget |
| **Acteur principal** | Utilisateur |
| **Objectif** | Restreindre les données affichées par un widget à partir de critères de filtrage. |

**Préconditions :**
- L'utilisateur consulte un tableau de bord.
- Le widget supporte le filtrage.

**Scénario nominal :**
1. L'utilisateur ouvre le panneau de filtres d'un widget ou du tableau de bord global.
2. Le système affiche les colonnes filtrables du dataset source.
3. L'utilisateur sélectionne une colonne, un opérateur et une valeur.
4. Le système régénère la requête SQL avec la clause `WHERE` correspondante et met à jour le rendu du widget.

**Scénarios alternatifs :**
- **Valeur de filtre vide :** Le système ignore le filtre ou affiche toutes les données.

**Postconditions :**
- Les données du widget sont filtrées selon les critères définis. La configuration de filtre est persistée dans `filters_json`.

---

#### 2.3.4 Supprimer un widget

| Champ | Description |
|-------|-------------|
| **Nom** | Supprimer un widget |
| **Acteur principal** | Utilisateur |
| **Objectif** | Retirer un widget d'un tableau de bord. |

**Préconditions :**
- L'utilisateur est dans le Dashboard Builder.
- Le widget à supprimer existe dans le tableau de bord.

**Scénario nominal :**
1. L'utilisateur clique sur le bouton « Supprimer » du widget concerné.
2. Le système retire le widget de la liste des widgets du tableau de bord.
3. La suppression est effective après sauvegarde du tableau de bord.

**Postconditions :**
- Le widget est retiré de la configuration du tableau de bord.

---

### 2.4 Analyser les données avec l'IA

Cas d'utilisation global permettant à l'utilisateur de générer des analyses automatisées de ses tableaux de bord en utilisant le modèle d'IA Cohere.

---

#### 2.4.1 Déclencher une analyse IA

| Champ | Description |
|-------|-------------|
| **Nom** | Déclencher une analyse IA |
| **Acteur principal** | Utilisateur |
| **Objectif** | Générer une analyse intelligente d'un tableau de bord en envoyant ses données au modèle Cohere et en persistant les résultats. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire du tableau de bord.
- Le tableau de bord contient au moins un widget visible.
- La clé API Cohere est configurée sur le serveur (`COHERE_API_KEY` ou `cohere_api_key` dans la configuration du site).

**Scénario nominal :**
1. L'utilisateur clique sur « Analyser avec l'IA » depuis la vue du tableau de bord.
2. Le système collecte les données des widgets visibles (valeurs KPI, données de graphiques).
3. Le système construit un prompt structuré incluant le résumé du tableau de bord.
4. Le système envoie le prompt au modèle Cohere `command-a-03-2025`.
5. Le modèle retourne une réponse JSON structurée.
6. Le système parse la réponse et crée un document `BI AI Analysis` avec les sections suivantes : résumé court, résumé détaillé, interprétation des KPIs, interprétation des graphiques, tendances, anomalies, recommandations, niveau de confiance.
7. L'analyse est affichée à l'utilisateur.

**Scénarios alternatifs :**
- **Clé API manquante :** Le système affiche un message d'erreur de configuration.
- **Erreur API Cohere :** En cas d'échec de l'appel réseau ou de réponse invalide, le système affiche un message d'erreur et ne crée pas de document.
- **Tableau de bord vide :** Si aucun widget n'est visible, le système bloque l'analyse et informe l'utilisateur.

**Postconditions :**
- Un document `BI AI Analysis` est créé et associé au tableau de bord et au dataset.

---

#### 2.4.2 Consulter une analyse IA

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter une analyse IA |
| **Acteur principal** | Utilisateur |
| **Objectif** | Visualiser le contenu d'une analyse IA précédemment générée. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire de l'analyse (ou administrateur).
- L'analyse existe.

**Scénario nominal :**
1. L'utilisateur navigue vers la section « Analyses IA » ou depuis la page d'un tableau de bord.
2. Le système liste les analyses disponibles.
3. L'utilisateur clique sur une analyse.
4. Le système affiche toutes les sections : résumé, KPIs, graphiques, tendances, anomalies, recommandations, KPIs suggérés, graphiques suggérés, conclusion, niveau de confiance.

**Postconditions :**
- Aucune modification de l'état du système.

---

#### 2.4.3 Régénérer une analyse IA

| Champ | Description |
|-------|-------------|
| **Nom** | Régénérer une analyse IA |
| **Acteur principal** | Utilisateur |
| **Objectif** | Relancer l'analyse IA sur le même tableau de bord pour obtenir des insights actualisés. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire de l'analyse.
- La clé API Cohere est disponible.

**Scénario nominal :**
1. L'utilisateur clique sur « Régénérer » depuis la page de détail d'une analyse.
2. Le système relance le pipeline d'analyse IA complet (comme en 2.4.1).
3. Le document `BI AI Analysis` existant est mis à jour avec les nouvelles données.

**Postconditions :**
- Le document `BI AI Analysis` est mis à jour.

---

#### 2.4.4 Renommer une analyse IA

| Champ | Description |
|-------|-------------|
| **Nom** | Renommer une analyse IA |
| **Acteur principal** | Utilisateur |
| **Objectif** | Modifier le nom d'une analyse IA pour une meilleure organisation. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire de l'analyse.

**Scénario nominal :**
1. L'utilisateur clique sur l'action de renommage depuis la liste ou la page de détail.
2. Le système affiche un champ de saisie.
3. L'utilisateur saisit le nouveau nom et confirme.
4. Le système met à jour le champ `analysis_name`.

**Postconditions :**
- Le nom de l'analyse est mis à jour.

---

#### 2.4.5 Supprimer une analyse IA

| Champ | Description |
|-------|-------------|
| **Nom** | Supprimer une analyse IA |
| **Acteur principal** | Utilisateur |
| **Objectif** | Supprimer définitivement une analyse IA et ses favoris associés. |

**Préconditions :**
- L'utilisateur est authentifié et propriétaire de l'analyse (ou administrateur).

**Scénario nominal :**
1. L'utilisateur clique sur « Supprimer » et confirme.
2. Le système supprime les favoris associés à cette analyse, puis supprime le document `BI AI Analysis`.

**Postconditions :**
- L'analyse et ses favoris associés sont supprimés.

---

### 2.5 Gérer les favoris

Cas d'utilisation global permettant à l'utilisateur de marquer et de retrouver rapidement ses ressources favorites.

---

#### 2.5.1 Ajouter ou retirer un favori

| Champ | Description |
|-------|-------------|
| **Nom** | Ajouter ou retirer un favori |
| **Acteur principal** | Utilisateur |
| **Objectif** | Basculer le statut favori d'une ressource (jeu de données, tableau de bord ou analyse IA). |

**Préconditions :**
- L'utilisateur est authentifié.
- La ressource existe et est accessible par l'utilisateur.

**Scénario nominal :**
1. L'utilisateur clique sur l'icône favoris d'une ressource.
2. Le système vérifie si un document `BI Favorite` existe pour cet utilisateur et cette ressource.
3. **Si inexistant :** Le système crée un document `BI Favorite` avec le type de document (`BI Dataset`, `BI Dashboard` ou `BI AI Analysis`), le nom de la ressource et la date.
4. **Si existant :** Le système supprime le document `BI Favorite`.
5. L'interface met à jour l'icône favoris en conséquence.

**Postconditions :**
- Un document `BI Favorite` est créé ou supprimé selon le cas.

---

#### 2.5.2 Consulter les favoris

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter les favoris |
| **Acteur principal** | Utilisateur |
| **Objectif** | Accéder rapidement à la liste des ressources bookmarkées par l'utilisateur. |

**Préconditions :**
- L'utilisateur est authentifié.

**Scénario nominal :**
1. L'utilisateur navigue vers la section « Favoris » du menu.
2. Le système récupère tous les documents `BI Favorite` de l'utilisateur courant.
3. Le système affiche la liste groupée par type (Jeux de données, Tableaux de bord, Analyses IA) avec les labels et dates d'ajout.
4. L'utilisateur peut cliquer sur un favori pour accéder directement à la ressource.

**Scénarios alternatifs :**
- **Liste vide :** Le système affiche un message invitant l'utilisateur à ajouter des favoris.

**Postconditions :**
- Aucune modification de l'état du système.

---

### 2.6 Administrer la plateforme

Cas d'utilisation global réservé aux utilisateurs ayant le rôle `Administrator` ou `System Manager`, permettant la supervision globale de l'application.

---

#### 2.6.1 Consulter le tableau de bord administrateur

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter le tableau de bord administrateur |
| **Acteur principal** | Administrateur |
| **Objectif** | Visualiser les statistiques globales d'utilisation de la plateforme. |

**Préconditions :**
- L'utilisateur est authentifié avec le rôle `Administrator` ou `System Manager`.

**Scénario nominal :**
1. L'administrateur navigue vers la section « Admin » du menu.
2. Le système vérifie les droits et affiche le tableau de bord administrateur.
3. Le système calcule et affiche :
   - Nombre total de jeux de données, tableaux de bord et analyses IA sur la plateforme.
   - Utilisateur ayant généré le plus d'analyses IA.
   - Graphique des imports au fil du temps (ligne).
   - Taux d'utilisation des datasets (donut).
4. L'administrateur peut filtrer les statistiques par plage de dates.

**Scénarios alternatifs :**
- **Accès refusé :** Un utilisateur non administrateur tentant d'accéder à cette route reçoit une erreur d'autorisation.

**Postconditions :**
- Aucune modification de l'état du système.

---

#### 2.6.2 Gérer toutes les ressources

| Champ | Description |
|-------|-------------|
| **Nom** | Gérer toutes les ressources |
| **Acteur principal** | Administrateur |
| **Objectif** | Consulter, filtrer et supprimer les jeux de données, tableaux de bord et analyses IA de tous les utilisateurs. |

**Préconditions :**
- L'utilisateur est authentifié avec le rôle `Administrator` ou `System Manager`.

**Scénario nominal :**
1. L'administrateur navigue vers les sous-sections « Datasets », « Dashboards » ou « Analyses IA » du panneau admin.
2. Le système retourne toutes les ressources sans restriction de propriétaire.
3. L'administrateur peut effectuer des actions de suppression sur n'importe quelle ressource.
4. La suppression déclenche la même logique de cascade que pour les utilisateurs standard.

**Postconditions :**
- Les ressources supprimées et leurs dépendances sont effacées du système.

---

#### 2.6.3 Consulter les importations récentes

| Champ | Description |
|-------|-------------|
| **Nom** | Consulter les importations récentes |
| **Acteur principal** | Administrateur |
| **Objectif** | Auditer l'historique des imports de fichiers sur la plateforme. |

**Préconditions :**
- L'utilisateur est authentifié avec le rôle `Administrator` ou `System Manager`.

**Scénario nominal :**
1. L'administrateur accède à la section « Imports récents » du panneau admin.
2. Le système affiche les derniers documents `BI Import Job` : dataset importé, utilisateur, statut (Success/Failed), date de début/fin, nombre de lignes, message d'erreur éventuel.

**Postconditions :**
- Aucune modification de l'état du système.

---

## 3. Récapitulatif des cas d'utilisation

| # | Cas d'utilisation | Acteur | CU Global |
|---|-------------------|--------|-----------|
| 2.1.1 | Importer un jeu de données | Utilisateur | Gérer les jeux de données |
| 2.1.2 | Consulter un jeu de données | Utilisateur | Gérer les jeux de données |
| 2.1.3 | Renommer un jeu de données | Utilisateur | Gérer les jeux de données |
| 2.1.4 | Exporter un jeu de données | Utilisateur | Gérer les jeux de données |
| 2.1.5 | Supprimer un jeu de données | Utilisateur / Admin | Gérer les jeux de données |
| 2.2.1 | Créer un tableau de bord | Utilisateur | Gérer les tableaux de bord |
| 2.2.2 | Consulter un tableau de bord | Utilisateur | Gérer les tableaux de bord |
| 2.2.3 | Modifier un tableau de bord | Utilisateur | Gérer les tableaux de bord |
| 2.2.4 | Renommer un tableau de bord | Utilisateur | Gérer les tableaux de bord |
| 2.2.5 | Exporter un tableau de bord en image | Utilisateur | Gérer les tableaux de bord |
| 2.2.6 | Supprimer un tableau de bord | Utilisateur / Admin | Gérer les tableaux de bord |
| 2.3.1 | Ajouter un widget | Utilisateur | Gérer les widgets |
| 2.3.2 | Configurer un widget | Utilisateur | Gérer les widgets |
| 2.3.3 | Appliquer un filtre à un widget | Utilisateur | Gérer les widgets |
| 2.3.4 | Supprimer un widget | Utilisateur | Gérer les widgets |
| 2.4.1 | Déclencher une analyse IA | Utilisateur | Analyser avec l'IA |
| 2.4.2 | Consulter une analyse IA | Utilisateur | Analyser avec l'IA |
| 2.4.3 | Régénérer une analyse IA | Utilisateur | Analyser avec l'IA |
| 2.4.4 | Renommer une analyse IA | Utilisateur | Analyser avec l'IA |
| 2.4.5 | Supprimer une analyse IA | Utilisateur / Admin | Analyser avec l'IA |
| 2.5.1 | Ajouter ou retirer un favori | Utilisateur | Gérer les favoris |
| 2.5.2 | Consulter les favoris | Utilisateur | Gérer les favoris |
| 2.6.1 | Consulter le tableau de bord admin | Administrateur | Administrer la plateforme |
| 2.6.2 | Gérer toutes les ressources | Administrateur | Administrer la plateforme |
| 2.6.3 | Consulter les importations récentes | Administrateur | Administrer la plateforme |
