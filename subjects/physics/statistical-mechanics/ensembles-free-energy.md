---
concept_id: physics.statistical_mechanics.ensembles_free_energy
title: Statistical Ensembles, Partition Functions, Entropy & Free Energy
aliases: [physics.statistical_mechanics]
discipline: physics
area: statistical_mechanics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, derivation, proof, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, application, transfer]
edges:
  requires:
    - target: mathematics.probability.kl_divergence
      min_level: honors
      min_mastery: 3
    - target: physics.classical_mechanics.newtonian_lagrangian_mechanics
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.probability.kl_divergence
      weight: 0.55
---

## Canonical Scope
Microcanonical, canonical ($p_i = e^{-\beta E_i}/Z$, maximum-entropy derivation!), and grand-canonical ensembles; partition function $Z(\beta)$ as cumulant generator ($-\partial_\beta \log Z = \langle E \rangle$, $\partial_\beta^2 \log Z = \operatorname{Var}(E)$ — exact dual to statistical exponential families!); Helmholtz/Gibbs free energy, variational free energy $F[q] = \mathbb{E}_q[E] - T H(q)$ (direct bridge to ELBO & Energy-Based Models in ML), Ising model, and phase transitions.
