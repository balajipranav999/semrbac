# Cohesion-Aware Role Mining — Analysis Results

Metrics computed per `Cohesion_Analysis_Metrics_Plan.md`, sourced directly from
`Role_Catalog_CohesionAware.pdf` (alpha=0.5, delta=0.1, K=5). GT = 115 ground-truth
Azure roles, Standard = 47 Standard-mined roles, Global = 91 Global-mined roles.

## 1. Headline comparison table

| | GT | Standard | Global |
|---|---|---|---|
| Role count | 115 | 47 | 91 |
| Mean size | 13.93 | 12.49 | 9.14 |
| Median size | 6 | 2 | 4 |
| Mean cohesion | 0.4760 | 0.7367 | 0.6793 |
| Mean Jaccard | — | 0.3600 | 0.3433 |

## 2. Role-size distribution

| Bucket | GT | Standard | Global |
|---|---|---|---|
| 1 | 16 | 19 | 21 |
| 2 | 16 | 5 | 13 |
| 3–5 | 19 | 7 | 16 |
| 6–10 | 33 | 3 | 20 |
| 11–20 | 12 | 3 | 7 |
| 21–50 | 11 | 6 | 13 |
| 50+ | 8 | 4 | 1 |

## 3. Trivial-role audit

| | GT | Standard | Global |
|---|---|---|---|
| Size ≤2 | 32 (27.8%) | 24 (51.1%) | 34 (37.4%) |
| Size ==1 | 16 (13.9%) | 19 (40.4%) | 21 (23.1%) |

Exact-match-to-GT (Jaccard = 1.0) among trivial mined roles:

| | Standard | Global |
|---|---|---|
| Size-1 roles: exact match / total | 2 / 19 | 2 / 21 |
| Size-2 roles: exact match / total | 0 / 5 | 0 / 13 |

## 4. Cohesion excluding singleton roles (size ≥2 only)

| | GT | Standard | Global |
|---|---|---|---|
| Mean cohesion (size ≥2) | 0.3913 (n=99) | 0.5580 (n=28) | 0.5831 (n=70) |

## 5. Jaccard coherence-tier breakdown

| Tier | Standard | Global |
|---|---|---|
| High (>0.7) | 4 | 6 |
| Medium (>0.3–0.7) | 22 | 40 |
| Low (≤0.3) | 21 | 45 |

## 6. Notable outliers

- **Largest / least coherent GT role**: Global Administrator — 213 permissions, cohesion 0.2191.
- **Lowest-cohesion GT role overall**: Password Administrator — only 2 permissions, cohesion 0.0600 (small role size does not guarantee coherence).
- **Lowest-cohesion Standard-mined role**: Role_33 — 79 permissions, cohesion 0.2357, best match Global Administrator (Jaccard 0.3709).
- **Lowest-cohesion Global-mined role**: Role_90 — 13 permissions, cohesion 0.2735, best match Intune Administrator (Jaccard 0.3421).
- **Cohesion range**: GT 0.0600–1.0000, Standard 0.2357–1.0000, Global 0.2735–1.0000.
