---
concept_id: mathematics.linear_algebra.svd
title: Singular Value Decomposition, Pseudoinverse & Low-Rank Approximation
aliases: [linear_algebra.svd]
discipline: mathematics
area: linear_algebra
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application]
edges:
  requires:
    - target: mathematics.linear_algebra.eigendecomposition
      min_level: undergraduate
      min_mastery: 4
  encompasses:
    - target: mathematics.linear_algebra.eigendecomposition
      weight: 0.70
---

## Canonical Scope
Existence and geometry of $A = U\Sigma V^\top$, connection to four fundamental subspaces and eigendecompositions of $A^\top A$ and $AA^\top$, operator/Frobenius/nuclear norms, Eckart-Young-Mirsky best rank-$k$ approximation theorem, Moore-Penrose pseudoinverse $A^+$, condition number $\kappa(A) = \sigma_{\max}/\sigma_{\min}$, and Principal Component Analysis (PCA).
