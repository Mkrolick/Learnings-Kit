---
concept_id: machine_learning.reinforcement_learning.mdps_policy_gradients
title: Markov Decision Processes, Bellman Operators, Policy Gradients & RLHF/RLVR
aliases: [ml.reinforcement_learning]
discipline: machine_learning
area: reinforcement_learning
levels_available: [honors, graduate, research]
default_target_level: graduate
knowledge_types: [definition, theorem, derivation, proof, computational, research]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.probability.random_variables_moments
      min_level: honors
      min_mastery: 4
    - target: mathematics.probability.kl_divergence
      min_level: honors
      min_mastery: 4
    - target: machine_learning.deep_learning.backprop_optimization_architectures
      min_level: honors
      min_mastery: 3
---

## Canonical Scope
MDPs, Bellman expectation and optimality operators ($\gamma$-contraction in $\|\cdot\|_\infty$ via Banach fixed-point theorem!), value/policy iteration, TD/Q-learning, **Policy Gradient Theorem** ($\nabla_\theta J(\pi_\theta) = \mathbb{E}[\nabla_\theta \log \pi_\theta(a \mid s) A^{\pi}(s, a)]$ — direct score-function estimator identity!), variance reduction (GAE), KL-regularized policy optimization (TRPO/PPO/GRPO/DPO), and reward-hacking/identifiability failure modes.
