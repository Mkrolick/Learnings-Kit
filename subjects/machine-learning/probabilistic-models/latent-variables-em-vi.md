---
concept_id: machine_learning.probabilistic_models.latent_variables_em_vi
title: Latent-Variable Models, Expectation-Maximization (EM), Variational Inference & Diffusion
aliases: [machine_learning.probabilistic_models.expectation_maximization, machine_learning.probabilistic_models.em_algorithm, ml.probabilistic_models]
discipline: machine_learning
area: probabilistic_models
levels_available: [honors, graduate, research]
default_target_level: graduate
knowledge_types: [definition, theorem, derivation, proof, computational, research]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.statistics.mle
      min_level: honors
      min_mastery: 4
    - target: mathematics.probability.kl_divergence
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.statistics.mle
      weight: 0.75
    - target: mathematics.probability.kl_divergence
      weight: 0.80
---

## Canonical Scope
Marginal log-likelihood $\log p_\theta(x) = \operatorname{ELBO}(\theta, q) + D_{\mathrm{KL}}(q(z) \,\|\, p_\theta(z \mid x))$, **Expectation-Maximization** as coordinate ascent on $\operatorname{ELBO}$ (monotonic ascent proof & local convergence rate governed by missing-information fraction), Gaussian Mixture Models, Variational Autoencoders (reparameterization vs. score-function REINFORCE gradient variance), continuous/discrete **Score Matching & Diffusion / Masked Diffusion Language Models (MDLMs)**.
