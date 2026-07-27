"""
Paper 1 -- Phase 3: metric & calibration-transfer analysis library.

Implements exactly the pre-registered measurement layer (no more, no less):
  - Discrimination: ROC AUC                       (prereg 4.4)
  - Calibration:    adaptive-binned ECE, Brier    (prereg 4.4)
  - Selective:      risk-coverage, AURC, acc@cov, cov@risk
  - Calibration maps: Platt (temperature-scaling analog for scalar signals,
    PRIMARY), isotonic (robustness), L1-logistic (fused/secondary only)
  - Frozen-map transfer protocol: fit M on source, freeze, evaluate on
    target; oracle M* on target; transfer gap Delta; cost of non-transfer
    (design doc 5.4)
  - Per-signal analysis (PRIMARY) + group gap_diff + the interaction
    gap_diff(cross) - gap_diff(same)               (prereg 5.1)
  - Paired bootstrap CIs on every metric/gap/interaction (prereg 5.4)
  - Matched-pair permutation test (position vs value variant, prereg 5.2)
  - Reliability-diagram + risk-coverage plotting helpers

Input interface: a flat per-(field x model x engine) table (pandas DataFrame)
with columns:
  condition   in {"source", "foil_target", "cross_target", ...}
  is_correct  in {0, 1}
  <signal columns>  named after the schema's derived_signals slots, e.g.
      td_ocr_conf_value_region, td_position_agreement,
      ti_seq_logprob_mean, ti_value_agreement, ...
Phase 4 wires content_list JSON -> this table (trivial given derived_signals).

Phase-3 status: synthetic-only. No real data may flow through this module
before the OSF timestamp (working rule 3).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass, field


# --------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------

def roc_auc(scores, y):
    """Rank-based ROC AUC (Mann-Whitney), tie-aware. NaN if one class absent."""
    from sklearn.metrics import roc_auc_score
    y = np.asarray(y, dtype=int)
    if y.min() == y.max():
        return float("nan")
    return float(roc_auc_score(y, np.asarray(scores, dtype=float)))


def adaptive_ece(p, y, n_bins: int = 10):
    """Equal-mass (quantile-binned) ECE -- the pre-registered calibration
    metric (vanilla fixed-width ECE is not used alone)."""
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    edges = np.quantile(p, np.linspace(0.0, 1.0, n_bins + 1))
    edges[0] -= 1e-12
    edges[-1] += 1e-12
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, n_bins - 1)
    ece = 0.0
    n = len(p)
    for b in range(n_bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        ece += (nb / n) * abs(y[m].mean() - p[m].mean())
    return float(ece)


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def risk_coverage(scores, y):
    """Sort by confidence (desc). coverage[k]=k/N, risk[k]=errors among top-k / k."""
    scores = np.asarray(scores, dtype=float)
    y = np.asarray(y, dtype=float)
    order = np.argsort(-scores, kind="mergesort")
    y_sorted = y[order]
    k = np.arange(1, len(y) + 1, dtype=float)
    risk = 1.0 - np.cumsum(y_sorted) / k
    coverage = k / len(y)
    return coverage, risk


def aurc(scores, y):
    """Area under the risk-coverage curve (mean prefix risk). Lower = better."""
    _, risk = risk_coverage(scores, y)
    return float(risk.mean())


def accuracy_at_coverage(scores, y, cov: float = 0.8):
    coverage, risk = risk_coverage(scores, y)
    k = max(1, int(np.ceil(cov * len(y))) - 1)
    return float(1.0 - risk[k])


def coverage_at_risk(scores, y, max_risk: float = 0.05):
    coverage, risk = risk_coverage(scores, y)
    ok = coverage[risk <= max_risk]
    return float(ok.max()) if len(ok) else 0.0


# --------------------------------------------------------------------------
# Calibration maps (design doc 5.4: temperature primary; isotonic + L1 robustness)
# --------------------------------------------------------------------------

class PlattMap:
    """sigma(a*s + b) on a scalar signal -- the temperature-scaling analog for
    arbitrary scalar signals (for logprob-type signals s is already log-odds
    scaled, so this IS temperature+bias). PRIMARY map. Monotone, so the raw
    signal's ranking (AUC/AURC) is preserved by construction; only the
    probability SCALE is learned -- which is exactly what 'frozen map
    calibration-only failure' (design doc 1, failure mode 2) is about."""

    def fit(self, s, y):
        from sklearn.linear_model import LogisticRegression
        self._lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        self._lr.fit(np.asarray(s, dtype=float).reshape(-1, 1),
                     np.asarray(y, dtype=int))
        return self

    def predict(self, s):
        p = self._lr.predict_proba(np.asarray(s, dtype=float).reshape(-1, 1))[:, 1]
        return np.clip(p, 1e-6, 1 - 1e-6)


class IsotonicMap:
    """Non-parametric monotone map (robustness check)."""

    def fit(self, s, y):
        from sklearn.isotonic import IsotonicRegression
        self._ir = IsotonicRegression(y_min=1e-6, y_max=1 - 1e-6,
                                      out_of_bounds="clip", increasing="auto")
        self._ir.fit(np.asarray(s, dtype=float), np.asarray(y, dtype=float))
        return self

    def predict(self, s):
        return self._ir.predict(np.asarray(s, dtype=float))


class L1LogisticMap:
    """Multivariate Lasso-logistic (ExtractConf's M8 analog). SECONDARY:
    fused-per-group deployment comparison only -- never the primary per-signal
    analysis (prereg 5.3)."""

    def fit(self, S, y):
        from sklearn.linear_model import LogisticRegression
        self._lr = LogisticRegression(penalty="l1", solver="liblinear", C=1.0)
        self._lr.fit(np.asarray(S, dtype=float), np.asarray(y, dtype=int))
        return self

    def predict(self, S):
        p = self._lr.predict_proba(np.asarray(S, dtype=float))[:, 1]
        return np.clip(p, 1e-6, 1 - 1e-6)


# --------------------------------------------------------------------------
# Frozen-map transfer protocol (design doc 5.4)
# --------------------------------------------------------------------------

METRICS = ("auc", "aece", "brier", "aurc")


def _metric_block(p, y):
    return {
        "auc": roc_auc(p, y),
        "aece": adaptive_ece(p, y),
        "brier": brier(p, y),
        "aurc": aurc(p, y),
        "acc@0.8cov": accuracy_at_coverage(p, y, 0.8),
        "cov@0.05risk": coverage_at_risk(p, y, 0.05),
    }


@dataclass
class SignalTransferResult:
    signal: str
    condition: str
    source_metrics: dict
    target_frozen: dict          # target under frozen M  (THE transfer setting)
    target_oracle: dict          # target under oracle M* (recalibration ceiling)
    transfer_gap: dict = field(default_factory=dict)      # target_frozen - source
    cost_of_non_transfer: dict = field(default_factory=dict)  # frozen - oracle

    def __post_init__(self):
        keys = set(self.source_metrics) & set(self.target_frozen)
        self.transfer_gap = {k: self.target_frozen[k] - self.source_metrics[k]
                             for k in keys}
        self.cost_of_non_transfer = {
            k: self.target_frozen[k] - self.target_oracle[k]
            for k in set(self.target_frozen) & set(self.target_oracle)}


def transfer_analysis(source_df, target_df, signal, condition,
                      map_cls=PlattMap):
    """Fit M on source, FREEZE, evaluate on target; also fit oracle M* on
    target. Returns per-signal SignalTransferResult (per-signal = PRIMARY)."""
    s_src, y_src = source_df[signal].to_numpy(), source_df["is_correct"].to_numpy()
    s_tgt, y_tgt = target_df[signal].to_numpy(), target_df["is_correct"].to_numpy()
    M = map_cls().fit(s_src, y_src)                     # frozen
    Mstar = map_cls().fit(s_tgt, y_tgt)                 # oracle ceiling
    return SignalTransferResult(
        signal=signal, condition=condition,
        source_metrics=_metric_block(M.predict(s_src), y_src),
        target_frozen=_metric_block(M.predict(s_tgt), y_tgt),
        target_oracle=_metric_block(Mstar.predict(s_tgt), y_tgt),
    )


def per_signal_table(df, td_signals, ti_signals, conditions=("foil_target",
                     "cross_target"), source_condition="source",
                     map_cls=PlattMap):
    """PRIMARY analysis: each signal's transfer gap on its own (prereg 5.1)."""
    src = df[df["condition"] == source_condition]
    rows = []
    for cond in conditions:
        tgt = df[df["condition"] == cond]
        for grp, signals in (("TD", td_signals), ("TI", ti_signals)):
            for sig in signals:
                r = transfer_analysis(src, tgt, sig, cond, map_cls)
                row = {"signal": sig, "group": grp, "condition": cond}
                for m in ("auc", "aece", "brier", "aurc"):
                    row[f"src_{m}"] = r.source_metrics[m]
                    row[f"tgt_{m}"] = r.target_frozen[m]
                    row[f"gap_{m}"] = r.transfer_gap[m]
                    row[f"cnt_{m}"] = r.cost_of_non_transfer[m]
                rows.append(row)
    return pd.DataFrame(rows)


def gap_diff_and_interaction(table, metric="aece",
                             cross="cross_target", same="foil_target"):
    """gap_diff(cond) = mean gap over TD signals - mean gap over TI signals.
    Interaction = gap_diff(cross) - gap_diff(same). (prereg H1b / 5.1)"""
    gd = {}
    for cond in (cross, same):
        sub = table[table["condition"] == cond]
        gd[cond] = (sub[sub["group"] == "TD"][f"gap_{metric}"].mean()
                    - sub[sub["group"] == "TI"][f"gap_{metric}"].mean())
    return {"gap_diff_cross": gd[cross], "gap_diff_same": gd[same],
            "interaction": gd[cross] - gd[same]}


# --------------------------------------------------------------------------
# Uncertainty: paired bootstrap + matched-pair permutation (prereg 5.2/5.4)
# --------------------------------------------------------------------------

def bootstrap_interaction(df, td_signals, ti_signals, metric="aece",
                          B=1000, map_cls=PlattMap, seed=0,
                          cross="cross_target", same="foil_target",
                          source_condition="source"):
    """Paired bootstrap on the interaction. Pairing structure: within each
    condition, all signals are evaluated on the SAME resampled field indices
    (signals live on the same fields), and the source resample refits every
    frozen map -- so map-fitting variability is included. Returns point
    estimate (full data) + percentile CI + bootstrap draws."""
    rng = np.random.default_rng(seed)
    src = df[df["condition"] == source_condition].reset_index(drop=True)
    tgt = {c: df[df["condition"] == c].reset_index(drop=True)
           for c in (cross, same)}
    signals = list(td_signals) + list(ti_signals)
    point = gap_diff_and_interaction(
        per_signal_table(df, td_signals, ti_signals,
                         conditions=(same, cross), map_cls=map_cls),
        metric=metric, cross=cross, same=same)["interaction"]

    draws = np.empty(B)
    for b in range(B):
        src_b = src.iloc[rng.integers(0, len(src), len(src))]
        gd = {}
        for cond in (cross, same):
            t = tgt[cond]
            t_b = t.iloc[rng.integers(0, len(t), len(t))]
            gaps = {}
            for sig in signals:
                M = map_cls().fit(src_b[sig].to_numpy(),
                                  src_b["is_correct"].to_numpy())
                m_src = _metric_block(M.predict(src_b[sig].to_numpy()),
                                      src_b["is_correct"].to_numpy())[metric]
                m_tgt = _metric_block(M.predict(t_b[sig].to_numpy()),
                                      t_b["is_correct"].to_numpy())[metric]
                gaps[sig] = m_tgt - m_src
            gd[cond] = (np.mean([gaps[s] for s in td_signals])
                        - np.mean([gaps[s] for s in ti_signals]))
        draws[b] = gd[cross] - gd[same]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"point": point, "ci_lo": float(lo), "ci_hi": float(hi),
            "draws": draws}


def matched_pair_permutation(df, pos_signal, val_signal, metric="aece",
                             n_perm=1000, map_cls=PlattMap, seed=0,
                             cross="cross_target", same="foil_target",
                             source_condition="source"):
    """H1c test: under the null 'evidence type does not matter', the
    position-variant and value-variant labels are exchangeable per field
    (same mechanism, same instances). Swap the two columns per field with
    prob 0.5 (consistently in source and each target), recompute the paired
    interaction I = [gap_pos - gap_val]_cross - [gap_pos - gap_val]_same,
    and report the two-sided permutation p-value."""
    rng = np.random.default_rng(seed)

    def paired_interaction(frame):
        t = per_signal_table(frame, [pos_signal], [val_signal],
                             conditions=(same, cross), map_cls=map_cls)
        return gap_diff_and_interaction(t, metric=metric, cross=cross,
                                        same=same)["interaction"]

    observed = paired_interaction(df)
    null = np.empty(n_perm)
    for i in range(n_perm):
        f = df.copy()
        swap = rng.random(len(f)) < 0.5
        a = f.loc[swap, pos_signal].to_numpy().copy()
        f.loc[swap, pos_signal] = f.loc[swap, val_signal].to_numpy()
        f.loc[swap, val_signal] = a
        null[i] = paired_interaction(f)
    p = float((np.abs(null) >= abs(observed)).mean())
    return {"observed": observed, "p_value": p, "null": null}


# --------------------------------------------------------------------------
# Plots (reliability diagram + risk-coverage) -- Phase 3 deliverable
# --------------------------------------------------------------------------

def reliability_diagram(ax, p, y, n_bins=10, label=None):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    edges = np.quantile(p, np.linspace(0, 1, n_bins + 1))
    edges[0] -= 1e-12
    edges[-1] += 1e-12
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, n_bins - 1)
    conf, acc = [], []
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        conf.append(p[m].mean())
        acc.append(y[m].mean())
    ax.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.6)
    ax.plot(conf, acc, "o-", label=label)
    ax.set_xlabel("mean predicted P(correct) [adaptive bins]")
    ax.set_ylabel("empirical accuracy")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


def risk_coverage_plot(ax, named_series):
    """named_series: {label: (scores, y)}"""
    for label, (s, y) in named_series.items():
        cov, risk = risk_coverage(s, y)
        ax.plot(cov, risk, label=f"{label} (AURC={aurc(s, y):.3f})")
    ax.set_xlabel("coverage")
    ax.set_ylabel("risk (error rate among accepted)")
    ax.legend(fontsize=8)
