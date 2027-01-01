---
concept_id: mathematics.statistics.hypothesis_testing_lrt
title: Neyman-Pearson Lemma, Likelihood Ratio Tests, Wilks' Theorem & Bootstrap
aliases: [mathematics.statistics.likelihood_ratio_test, statistics.testing]
discipline: mathematics
area: statistics
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, derivation, proof, computational, transfer]
dimensions_relevant: [conceptual, computational, derivation, proof, application]
edges:
  requires:
    - target: mathematics.statistics.mle
      min_level: honors
      min_mastery: 4
    - target: mathematics.statistics.fisher_information_crlb
      min_level: honors
      min_mastery: 4
  encompasses:
    - target: mathematics.statistics.mle
      weight: 0.75
    - target: mathematics.statistics.fisher_information_crlb
      weight: 0.70
---

## Canonical Scope
Type I/II errors, size, power function $\beta(\theta)$, **Neyman-Pearson Fundamental Lemma** (optimality of simple-vs-simple likelihood ratio tests), Monotone Likelihood Ratio (Karlin-Rubin UMP tests), **Generalized Likelihood Ratio Test** $\Lambda_n = 2(\ell_n(\hat{\theta}) - \ell_n(\hat{\theta}_0))$ and **Wilks' Theorem** ($\Lambda_n \xrightarrow{d} \chi^2_{d - d_0}$ under $H_0$ when $\theta_0$ lies in the relative interior of a smooth submanifold $\Theta_0 \subset \operatorname{int}(\Theta)$ with $I(\theta_0) \succ 0$), asymptotic equivalence of Wald, Score (Rao), and LRT statistics, test-confidence set inversion duality, multiple testing (Bonferroni, Benjamini-Hochberg FDR), empirical CDF (DKW inequality), and nonparametric bootstrap.
