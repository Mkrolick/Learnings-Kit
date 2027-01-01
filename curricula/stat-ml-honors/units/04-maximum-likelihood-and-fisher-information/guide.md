# Unit 04 Guide: Maximum Likelihood Estimation, Fisher Information, and Asymptotic Efficiency

## 1. Beyond plug-in score differentiation
Introductory statistics courses often reduce maximum likelihood to setting $\frac{d}{d\theta}\log L_n(\theta) = 0$. Honors mathematical statistics answers five structural questions behind that recipe:

1. Why does maximizing empirical log-likelihood recover the true parameter $\theta_0$? (KL divergence $D_{\mathrm{KL}}(P_{\theta_0} \,\|\, P_\theta) \ge 0$, identifiability, and why pointwise LLN fails without uniform convergence $\sup_{\theta \in \Theta}|\bar{\ell}_n(\theta) - \ell(\theta)| \xrightarrow{p} 0$.)
2. What is the information-theoretic lower bound on estimator variance? (Score covariance, Fisher Information $I(\theta)$, and the Cramer-Rao Lower Bound.)
3. Why does the MLE achieve that optimal variance floor as $n \to \infty$ in smooth models? (Mean-value Taylor expansion of the score equation around $\theta_0$, CLT on the score, WLLN on the empirical Hessian, and Slutsky's theorem.)
4. When does MLE fail? (Boundary supports such as $\operatorname{Unif}(0, \theta)$ where error scales as $O_p(n^{-1})$ instead of $O_p(n^{-1/2})$; non-identifiable models; unbounded mixture likelihoods; high-dimensional Neyman-Scott nuisance parameters where $d \asymp n$.)
5. What happens in machine learning when the true distribution $Q$ lies outside $\mathcal{P} = \{P_\theta : \theta \in \Theta\}$? (Cross-entropy minimization converges to the KL projection $\theta^* = \arg\min_\theta D_{\mathrm{KL}}(Q \,\|\, P_\theta)$, Bartlett's identity $J(\theta^*) = K(\theta^*)$ need not hold, and asymptotic variance follows the Huber-White sandwich matrix $J^{-1} K J^{-1}$.)

## 2. Notation

| Object | Notation | Reference |
|---|---|---|
| Statistical model | $\mathcal{P} = \{P_\theta : \theta \in \Theta \subseteq \mathbb{R}^d\}$, density $p_\theta = dP_\theta/d\mu$ | Wasserman §9.1; Casella & Berger §7.1 |
| Likelihood and log-likelihood | $L_n(\theta) = \prod_{i=1}^n p_\theta(X_i)$, $\ell_n(\theta) = \log L_n(\theta)$, $\bar{\ell}_n(\theta) = \frac{1}{n}\ell_n(\theta)$ | Casella & Berger §7.2.2; Wasserman §9.3 |
| Score vector | $s(\theta; x) = \nabla_\theta \log p_\theta(x)$, $S_n(\theta) = \sum_{i=1}^n s(\theta; X_i)$ | Wasserman §9.6; Casella & Berger §7.3.2 |
| Fisher Information (1 obs.) | $I_1(\theta) = \operatorname{Cov}_\theta(s(\theta; X)) = -\mathbb{E}_\theta[\nabla_\theta^2 \log p_\theta(X)]$ (under regularity) | Wasserman §9.6; Casella & Berger §7.3.2 |

## 3. Derivations to reconstruct without notes

1. Functional equivariance for non-injective maps: define the profile likelihood $\tilde{L}(\tau) = \sup_{\theta : g(\theta) = \tau} L_n(\theta)$ and prove $\hat{\tau}_{\mathrm{MLE}} = g(\hat{\theta}_{\mathrm{MLE}})$ without assuming $g^{-1}$ exists.
2. Score mean-zero and Bartlett second-derivative identity: differentiate $\int_{\mathcal{X}} p_\theta(x)\,d\mu(x) = 1$ twice with respect to $\theta$, stating both conditions required for Leibniz/Dominated Convergence interchange (parameter-independent support and integrable dominating envelopes).
3. Cramer-Rao inequality and attainment: apply Cauchy-Schwarz to $\operatorname{Cov}_\theta(T(X), S_n(\theta)) = \psi'(\theta)$, and use the Cauchy-Schwarz equality condition to prove finite-sample attainment forces a 1-parameter canonical exponential family.
4. Asymptotic normality and efficiency: expand $0 = \bar{\ell}_n'(\hat{\theta}_n) = \bar{\ell}_n'(\theta_0) + \bar{\ell}_n''(\tilde{\theta}_n)(\hat{\theta}_n - \theta_0)$ and justify the limit $\sqrt{n}(\hat{\theta}_n - \theta_0) \xrightarrow{d} \mathcal{N}(0, I_1(\theta_0)^{-1})$.
5. Cross-entropy and Natural Gradient: show that empirical cross-entropy minimization is conditional MLE and that preconditioning gradient steps by $I(\theta)^{-1}$ makes step directions invariant to smooth reparameterizations.
