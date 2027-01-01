---
concept_id: mathematics.probability.kl_divergence
title: Shannon Entropy, Kullback-Leibler Divergence & Information Inequalities
aliases: [probability.kl_divergence, information_theory.kl]
discipline: mathematics
area: probability
levels_available: [undergraduate, honors, graduate]
default_target_level: honors
knowledge_types: [definition, theorem, proof, derivation, transfer]
dimensions_relevant: [conceptual, derivation, proof, application, transfer]
edges:
  requires:
    - target: mathematics.probability.random_variables_moments
      min_level: undergraduate
      min_mastery: 4
    - target: mathematics.optimization.convexity_duality
      min_level: undergraduate
      min_mastery: 3
  encompasses:
    - target: mathematics.probability.random_variables_moments
      weight: 0.50
---

## Canonical Scope
Shannon entropy $H(P)$, cross-entropy $H(P, Q) = -\mathbb{E}_P[\log q(X)]$, **Kullback-Leibler divergence** ($D_{\mathrm{KL}}(P \,\|\, Q) = \mathbb{E}_P[\log(dP/dQ)]$ when $P \ll Q$, and $+\infty$ otherwise), Gibbs' inequality ($D_{\mathrm{KL}}(P \,\|\, Q) \ge 0$ with equality iff $P = Q$ a.e. via strict Jensen on $-\log$), asymmetry of forward vs. reverse KL (mode-covering vs. mode-seeking), mutual information $I(X; Y)$, Pinsker's inequality $\|P - Q\|_{\mathrm{TV}} \le \sqrt{\frac{1}{2} D_{\mathrm{KL}}(P \,\|\, Q)}$, and under standard smoothness/support regularity conditions (differentiation twice under the integral sign with interior $\theta$), local quadratic curvature $D_{\mathrm{KL}}(P_\theta \,\|\, P_{\theta + \delta}) = \frac{1}{2}\delta^\top I(\theta)\delta + o(\|\delta\|^2)$.
