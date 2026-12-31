---
concept_id: physics.classical_mechanics.newtonian_lagrangian_mechanics
title: Newtonian, Variational & Lagrangian/Hamiltonian Mechanics
aliases: [physics.mechanics]
discipline: physics
area: classical_mechanics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, transfer]
edges:
  requires:
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: honors
      min_mastery: 4
    - target: mathematics.linear_algebra.eigendecomposition
      min_level: undergraduate
      min_mastery: 3
---

## Canonical Scope
Conservation laws and symmetries, non-inertial frames, central-force orbits, principle of stationary action $\delta S = \delta \int L(q, \dot{q}, t)\,dt = 0$, Euler-Lagrange equations, Noether's theorem, coupled small oscillations (normal modes via generalized eigenvalue problem $\det(K - \omega^2 M) = 0$), rigid-body inertia tensor, and Legendre transform to Hamiltonian phase space & Poisson brackets.
