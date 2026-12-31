---
concept_id: mathematics.calculus.multivariable_taylor_hessian
title: Multivariable Differentiation, Jacobians, Taylor Expansions & Hessians
aliases: [calculus.multivariable, mathematics.calculus.multivariable_differentiation_integration]
discipline: mathematics
area: calculus
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, computational, proof]
dimensions_relevant: [conceptual, computational, derivation, proof, application]
edges:
  requires:
    - target: mathematics.calculus.single_variable_analysis
      min_level: undergraduate
      min_mastery: 4
    - target: mathematics.linear_algebra.vector_spaces_linear_maps
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.calculus.single_variable_analysis
      weight: 0.60
---

## Canonical Scope
Fréchet derivative as a total linear approximation $Df(x) \in \mathcal{L}(\mathbb{R}^n, \mathbb{R}^m)$, chain rule $D(g \circ f)(x) = Dg(f(x))Df(x)$, symmetry of mixed partials ($C^2$), quadratic multivariable Taylor expansion with remainder, definite/indefinite Hessian classification, Inverse and Implicit Function Theorems, and change-of-variables Jacobian determinant $|\det J_\Phi|$ in multiple integrals.
