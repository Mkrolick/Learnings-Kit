---
concept_id: mathematics.probability.random_variables_moments
title: Random Variables, Joint Distributions, Conditional Expectation & MGFs
aliases: [mathematics.probability.joint_distributions, probability.random_variables]
discipline: mathematics
area: probability
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, computational, proof, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.probability.probability_spaces_conditional
      min_level: undergraduate
      min_mastery: 4
    - target: mathematics.calculus.multivariable_taylor_hessian
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.probability.probability_spaces_conditional
      weight: 0.70
    - target: mathematics.calculus.multivariable_taylor_hessian
      weight: 0.45
---

## Canonical Scope
CDFs, PMFs, PDFs, joint/marginal/conditional densities, multivariate change-of-variables Jacobian transformations, Law of the Unconscious Statistician, covariance matrices $\Sigma \succeq 0$, **Conditional Expectation** $\mathbb{E}[Y \mid X]$ as an orthogonal $L^2$ projection (tower property $\mathbb{E}[\mathbb{E}[Y \mid X]] = \mathbb{E}[Y]$ and **Law of Total Variance** $\operatorname{Var}(Y) = \mathbb{E}[\operatorname{Var}(Y \mid X)] + \operatorname{Var}(\mathbb{E}[Y \mid X])$), Moment Generating Functions $M_X(t)$ and Characteristic Functions $\varphi_X(t)$, and canonical parametric families (Bernoulli, Binomial, Poisson, Geometric, Exponential, Gamma, Beta, Dirichlet, Multivariate Gaussian).
