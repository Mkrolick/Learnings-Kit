---
concept_id: machine_learning.deep_learning.backprop_optimization_architectures
title: Autodiff, Cross-Entropy/MLE Objectives, Optimization Dynamics & Transformers/SSMs
aliases: [machine_learning.deep_learning.cross_entropy_training, machine_learning.deep_learning.cross_entropy_loss, ml.deep_learning]
discipline: machine_learning
area: deep_learning
levels_available: [undergraduate, honors, graduate, research]
default_target_level: graduate
knowledge_types: [definition, derivation, computational, conceptual, research]
dimensions_relevant: [conceptual, computational, derivation, application, transfer]
edges:
  requires:
    - target: mathematics.statistics.mle
      min_level: undergraduate
      min_mastery: 4
    - target: computer_science.numerical_methods.numerical_linear_algebra_optimization
      min_level: honors
      min_mastery: 3
    - target: mathematics.optimization.convexity_duality
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.statistics.mle
      weight: 0.50
---

## Canonical Scope
Reverse-mode autodiff computation graphs, cross-entropy / NLL as conditional MLE, initialization & signal propagation (Xavier/He, LayerNorm/RMSNorm, residual highways), SGD/AdamW/Muon & Natural Gradient (Fisher Information preconditioning!), scaled dot-product attention complexity & inductive biases, state-space models (Mamba/SSMs), and representation/self-supervised pretraining.
