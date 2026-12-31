---
concept_id: mathematics.optimization.convexity_duality
title: Convex Sets, Convex Functions, KKT Conditions & Lagrangian Duality
aliases: [optimization.convex]
discipline: mathematics
area: optimization
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application]
edges:
  requires:
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: honors
      min_mastery: 4
    - target: mathematics.linear_algebra.eigendecomposition
      min_level: undergraduate
      min_mastery: 4
  encompasses:
    - target: mathematics.calculus.multivariable_taylor_hessian
      weight: 0.65
    - target: mathematics.linear_algebra.eigendecomposition
      weight: 0.55
---

## Canonical Scope
Convex sets, hyperplanes, first- and second-order characterizations of convexity ($\nabla^2 f(x) \succeq 0$), Jensen's inequality, strong convexity and $L$-smoothness, gradient descent & Newton's method convergence rates, Lagrangian duality, Slater's condition, and KKT optimality conditions.
