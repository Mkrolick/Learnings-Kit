---
concept_id: computer_science.numerical_methods.numerical_linear_algebra_optimization
title: Floating-Point Stability, Conditioning & Numerical Matrix Factorizations
aliases: [cs.numerical_methods]
discipline: computer_science
area: numerical_methods
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, application]
edges:
  requires:
    - target: mathematics.linear_algebra.svd
      min_level: honors
      min_mastery: 4
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: honors
      min_mastery: 3
  encompasses:
    - target: mathematics.linear_algebra.svd
      weight: 0.70
---

## Canonical Scope
IEEE-754 floating-point arithmetic, backward vs. forward stability, log-sum-exp numerical stabilization, LU/Cholesky/Householder QR factorizations, condition numbers in linear systems and least squares, power/Lanczos/Krylov eigenvalue iterations, quasi-Newton (BFGS/L-BFGS), and automatic differentiation (forward JVP vs. reverse VJP).
