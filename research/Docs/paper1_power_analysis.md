# Paper 1 — Power Analysis (Phase 2, Task 1) — Illustrative Sensitivity Analysis

**What this is:** an **illustrative sensitivity analysis** operationalising the pre-registered §3.3 rule "power the *interaction*." It maps how required sample size varies with plausible assumptions. It is **not** a fixed sample-size recommendation and **not** an empirical result — every number below is contingent on assumed parameters that become empirical only after the MVE (Phase 4). The design is frozen; this changes nothing in it.

**⚠️ Read the numbers correctly.** The sample sizes here (e.g., "n≈2000/cond") are **conditional on assumptions**, not targets. "Why 2000?" → "because we *assumed* signal AUC≈0.72 and a cross-script TD ECE degradation of ~0.05." Those assumptions are not yet measured. Treat every cell as *"if the world looks like X, you'd need N,"* a curve — not a plan.

### Assumption status (what is assumed vs. anchored vs. unknown)

| Quantity | Status | Becomes empirical when… |
|---|---|---|
| Effect size (cross-script TD ECE degradation, θ) | **Assumed** | MVE (Phase 4) measures realized TD ECE gap Bengali vs source |
| Signal quality (AUC, via τ) | **Literature-anchored** (ExtractConf 0.705–0.814) | MVE measures per-signal AUC on real Bangla fields |
| TD–TI error correlation (ρ) | **Unknown** | MVE estimates across-field correlation of TD & TI errors |
| Base rate (correctness prob distribution) | **Assumed** (U(0.05,0.95); conservative) | MVE measures the field-correctness distribution |
| ECE sampling behaviour | **Simulated** (from the above) | — derived, not independently assumed |
| Binning / test (10 equal-count bins, permutation-style) | **Fixed by design** (§11) | — registered |
| **Final sample size** | **NOT fixed** | set by re-running this with MVE numbers (pre-registration registered the *rule*) |

**Method (Monte Carlo, no real data).** Per field: true correctness prob `t~U(0.05,0.95)`, outcome `y~Bernoulli(t)`, frozen-map prediction `q = clip(t + shift + N(0,τ), 0,1)`. `τ` = per-item prediction noise (sets the signal's discrimination/AUC); `shift` = transfer-induced miscalibration (= ECE). TD and TI are **distinct noisy predictors of the same field's `y`** (paired). Primary statistic = the interaction `[ECE_TD − ECE_TI]_cross − [ECE_TD − ECE_TI]_same`. Effect knob `θ` = cross-script TD miscalibration; same-script and cross-script-TI held at 0.02 (both transfer). Power via 3–4k Monte-Carlo datasets vs the per-`n` null critical value (α=0.05, two-sided). Signal-quality range anchored to ExtractConf's reported AUCs (logprob-mean 0.705 … spatial 0.814); everything else assumed.

---

## Illustrative results (conditional on the assumptions above)

The **interaction (the sharpest claim) is the most demanding estimand**, and **in these simulations, signal quality (AUC) was one of the dominant drivers of power** — often mattering more than the nominal effect size. (This is a property of this estimator + calibration metric, not a universal law.)

*Cells below = "if signal AUC ≈ X and TD ECE degradation ≈ Y, you would need ≈ N per condition for 80% power." They are points on a sensitivity surface, not recommended N.*

| Regime (assumed signal AUC) | Large effect (θ=0.15, ~0.05–0.08 ECE) | Medium (θ=0.10) | Small (θ=0.05) |
|---|---|---|---|
| Cleaner (AUC~0.76) | ~500–800/cond | ~2000/cond | >3000/cond |
| Typical (AUC~0.72) | ~2000/cond | >3000/cond | >3000/cond |
| Noisy (AUC~0.68) | underpowered even at 3000/cond | — | — |

*(n = labeled fields **per script condition**; two conditions ⇒ ~2× total. All contingent on assumed parameters.)*

**Achievable core — the per-condition TD-vs-TI contrast (main effect, the safety-net claim):** under the same assumptions, a large effect at typical noise reaches 80% power near ~1200/cond — cheaper than the interaction, and publishable on its own.

**Lever — TD/TI error correlation (ρ, currently unknown):** *if* TD and TI calibration errors are correlated across fields (plausible — both worsen on blurry/hard fields, but unmeasured), the interaction reaches 80% power sooner:

| n/cond | ρ=0.0 | ρ=0.5 | ρ=0.8 |
|---|---|---|---|
| 800 | 43% | 56% | 74% |
| 1200 | 59% | 74% | 87% |
| 2000 | 82% | 91% | 98% |

---

## Implications for planning (contingent — not fixed targets)

*These are directional implications of the sensitivity analysis, to be confirmed against MVE-measured quantities before any number is committed.*

1. **Order-of-magnitude, not a target.** Under plausible assumptions, the interaction sits in the **hundreds-to-low-thousands of labeled fields per condition** range; the achievable per-condition contrast is somewhat cheaper. The *actual* number is not set here — it follows from MVE-measured AUC, effect, and ρ.
2. **Numeral stratum is *expected* to be favourable — a hypothesis, not evidence.** It is the cleanest identification by design (§5.3) and *expected* to be the higher-AUC regime → *expected* best power per label. **Caveat:** numeral/date fields are rarer per document, so hitting any target likely needs many documents. Both the "cleaner" expectation and the rarity must be measured, not assumed.
3. **The full interaction is the stretch; the per-condition contrast is the achievable core.** If the MVE shows noisy signals or a small realized effect, **invoke the pre-registered §3.3 descope** (lead with the strongest single contrast; interaction → exploratory). Already registered — not a new decision.
4. **Re-run before committing any N.** Once the MVE yields real AUC, effect magnitude, ρ, and base rate, re-run the embedded script with those values; the paper-committed N follows from that (the pre-registration registered the *rule*, so this is compliant).
5. **MVE must report realized signal AUC + effect size + ρ early** — those, not the nominal θ, decide reachability.

**Boundary note:** none of this changes a hypothesis, condition, metric, or analysis. It characterises how the labeling effort scales and operationalises the already-registered descope rule.

---

## Reproducible script (rerun with your MVE-measured AUC and effect)

```python
import numpy as np
def ece(pred,y,nb=10):
    o=np.argsort(pred);pred,y=pred[o],y[o];n=len(pred);e=np.linspace(0,n,nb+1).astype(int);s=0.0
    for a,b in zip(e[:-1],e[1:]):
        if b>a:s+=((b-a)/n)*abs(pred[a:b].mean()-y[a:b].mean())
    return s
def cond(n,sh_td,sh_ti,tau,rng,rho=0.0):
    t=rng.uniform(0.05,0.95,n);y=(rng.random(n)<t).astype(float)
    z=rng.multivariate_normal([0,0],[[tau**2,rho*tau**2],[rho*tau**2,tau**2]],n)
    return ece(np.clip(t+sh_td+z[:,0],0,1),y),ece(np.clip(t+sh_ti+z[:,1],0,1),y)
def inter(n,theta,tau,rng,rho=0.0,sh=0.02):
    a,b=cond(n,theta,sh,tau,rng,rho);c,d=cond(n,sh,sh,tau,rng,rho);return (a-b)-(c-d)
def power(n,theta,tau,rho=0.0,R=3000,seed=0):
    rng=np.random.default_rng(seed)
    crit=np.quantile(np.abs([inter(n,0.02,tau,rng,rho) for _ in range(R)]),.95)
    return np.mean(np.abs([inter(n,theta,tau,rng,rho) for _ in range(R)])>crit)
# tau: 0.15≈AUC0.76, 0.25≈0.72, 0.35≈0.68.  theta: cross-script TD miscalibration (ECE shift).
# example: print(power(n=1200, theta=0.15, tau=0.25, rho=0.5))
```

*Tune `tau` (from measured signal AUC), `theta` (from measured cross-script TD ECE degradation), and `rho` (measured TD–TI error correlation) with MVE pilot numbers, then read the N that clears 80%.*
