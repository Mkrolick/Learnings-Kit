---
concept_id: physics.quantum_mechanics.hilbert_space_operators
title: Quantum States, Hermitian Operators, Commutators & Schrödinger Dynamics
aliases: [physics.quantum_mechanics]
discipline: physics
area: quantum_mechanics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational]
dimensions_relevant: [conceptual, computational, derivation, proof, transfer]
edges:
  requires:
    - target: mathematics.linear_algebra.eigendecomposition
      min_level: honors
      min_mastery: 4
    - target: physics.waves_and_relativity.special_relativity_waves
      min_level: undergraduate
      min_mastery: 3
    - target: mathematics.probability.random_variables_moments
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.linear_algebra.eigendecomposition
      weight: 0.75
---

## Canonical Scope
Complex Hilbert spaces, Dirac bra-ket formalism, observables as self-adjoint operators (spectral theorem!), Born rule, Robertson-Schrödinger uncertainty relation $\sigma_A \sigma_B \ge \frac{1}{2}|\langle [A, B] \rangle|$, unitary time evolution $U(t) = e^{-iHt/\hbar}$, harmonic oscillator ladder operators, angular momentum $\mathfrak{su}(2)$ algebra, spin-$1/2$, and tensor-product entanglement.
