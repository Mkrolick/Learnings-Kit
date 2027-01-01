---
concept_id: mathematics.linear_algebra.eigendecomposition
title: Eigenvalues, Spectral Theorem & Positive Semidefinite Matrices
aliases: [mathematics.linear_algebra.symmetric_matrices_psd, linear_algebra.spectral_theorem]
discipline: mathematics
area: linear_algebra
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.linear_algebra.vector_spaces_linear_maps
      min_level: undergraduate
      min_mastery: 4
  encompasses:
    - target: mathematics.linear_algebra.vector_spaces_linear_maps
      weight: 0.65
---

## Canonical Scope (Referenced Across Linear Algebra, Statistics, ML & Quantum Mechanics)
Invariant subspaces, minimal and characteristic polynomials, algebraic vs. geometric multiplicity, inner product spaces, orthogonal projections, Gram-Schmidt, real and complex **Spectral Theorems** ($A = Q\Lambda Q^\top$ for real symmetric $A$), Rayleigh-Ritz variational characterization of eigenvalues, Courant-Fischer min-max theorem, and **Positive Semidefinite vs. Positive Definite** characterizations ($A \succeq 0 \iff x^\top A x \ge 0\ \forall x \iff A = B^\top B$; $A \succ 0 \iff x^\top A x > 0\ \forall x \neq 0 \iff A = B^\top B$ with $B$ of full column rank / unique Cholesky factor) and Loewner partial order.
