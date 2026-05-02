# BI Studio - Widgets et Dashboard Builder

## Vocabulaire UI

Le Dashboard Builder n'affiche pas les termes techniques backend.

| Backend | Interface |
| --- | --- |
| Mesure | Valeur à analyser |
| Dimension | Catégorie ou période |
| Agrégation | Type de calcul |
| SUM | Total |
| AVG | Moyenne |
| MIN | Minimum |
| MAX | Maximum |
| COUNT | Nombre |
| COUNT DISTINCT | Nombre unique |
| Axe X | Catégorie ou période |
| Axe Y | Valeur à afficher |

## Structure widget JSON

```json
{
  "id": "widget_001",
  "widget_type": "Chart",
  "title": "Top clients",
  "chart_type": "Bar",
  "category_field": "customer",
  "value_field": "amount",
  "calculation_type": "Total",
  "top_n": 10,
  "visible": true
}
```

## KPI

Configuration:

- nom
- valeur à analyser
- type de calcul
- format
- icône
- couleur
- ordre
- visibilité

Calculs:

- Total
- Moyenne
- Minimum
- Maximum
- Nombre
- Nombre unique

## Graphique

Configuration:

- titre
- dataset source
- catégorie ou période
- valeur à afficher
- type de calcul
- type de graphique
- filtres spécifiques
- tri
- limite Top N
- légende visible
- valeurs visibles
- format numérique

Types:

- Bar
- Line
- Pie
- Donut
- Histogram
- Gauge
- Combined
- Table
- KPI Card

## Règles Chart.js

- `Bar`: agrégation par catégorie, tri descendant.
- `Line`: agrégation par période, tri ascendant.
- `Pie`: catégorie faible cardinalité.
- `Donut`: catégorie faible cardinalité.
- `Histogram`: binning numérique côté backend, rendu Bar.
- `Gauge`: rendu Doughnut adapté.
- `Combined`: Bar + Line sur la même catégorie ou période.

## Ordre visuel dashboard

1. KPI Cards en haut, maximum 5.
2. Analyse IA au milieu.
3. Graphiques et tableaux en bas.

## Export

- graphique: canvas Chart.js vers PNG local.
- dashboard: capture de `.bi-dashboard-export-area`, envoyée au backend puis attachée au `BI Dashboard`.

