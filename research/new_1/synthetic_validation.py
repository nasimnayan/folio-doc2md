"""
Paper 1 -- Phase 3: synthetic test harness (design doc 14, gate 5).

Two layers, both with KNOWN answers (no real data, nothing to peek at):

  A. Hand-built ~50-field fixture (synthetic_fields_50.csv): a tiny,
     deterministic dry-run of the ENTIRE pipeline (per-signal table, gaps,
     interaction, plots). Column names mirror the content_list schema's
     derived_signals slots so Phase 4 wiring is a rename-free drop-in.

  B. Simulated worlds with injected ground truth: a generator whose knobs
     map 1:1 to the power script's parameters (tau ~ signal AUC, theta =
     cross-script TD miscalibration shift, rho = TD-TI error correlation),
     used to verify every metric / the transfer protocol / both pre-declared
     failure modes / the interaction statistic against known answers.

Validation checks (PASS/FAIL printed at the end):
  V1  AUC known answers (oracle ~1.0, coin ~0.5, designed AUC recovered)
  V2  adaptive ECE ~ 0 for a perfectly calibrated predictor; Brier matches
  V3  frozen map, identical target distribution -> all gaps ~ 0
  V4  failure mode 2 (calibration-only): shift -> ECE gap up, AUC gap ~ 0,
      oracle M* recovers (cost of non-transfer > 0 on ECE)
  V5  failure mode 1 (discrimination collapse): AUC gap strongly negative
  V6  interaction: H1-world -> positive on ECE, bootstrap CI excludes 0;
      null world -> CI covers 0 (soft check: 95% nominal)
  V7  matched-pair permutation: H1-world p small; null world p large (soft)
  V8  AURC / selective-prediction sanity (informative < coin; acc@cov > base)
  V9  fixture end-to-end dry run completes and is directionally sane
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

import trust_transfer_metrics as ttm

RNG = np.random.default_rng(20260702)
RESULTS = []


def check(name, ok, detail, soft=False):
    status = "PASS" if ok else ("WARN(5% nominal)" if soft else "FAIL")
    RESULTS.append((name, status, detail))
    print(f"[{status:>16}] {name} :: {detail}")


# --------------------------------------------------------------------------
# B. Simulator with known answers (knobs compatible with the power script)
# --------------------------------------------------------------------------

def auc_to_d(auc):
    """Two-Gaussian separation d giving a target AUC: AUC = Phi(d/sqrt(2))."""
    return float(np.sqrt(2.0) * norm.ppf(auc))


def gen_signal(y, auc, rng, shift=0.0, rho_partner=None):
    """Signal s ~ N(d*y + shift, 1); optional correlated noise with a partner
    signal (rho = TD-TI error correlation, the power script's rho knob)."""
    d = auc_to_d(auc)
    if rho_partner is None:
        noise = rng.normal(0, 1, len(y))
        return d * y + shift + noise, noise
    rho, partner_noise = rho_partner
    noise = rho * partner_noise + np.sqrt(1 - rho ** 2) * rng.normal(0, 1, len(y))
    return d * y + shift + noise, noise


def make_condition(n, condition, base_acc, spec, rng, rho=0.0):
    """spec: {signal_name: dict(auc=..., shift=..., group='TD'|'TI')}
    TD and TI noises are correlated at rho (paired predictors of same y)."""
    y = (rng.random(n) < base_acc).astype(int)
    df = pd.DataFrame({"condition": condition, "is_correct": y})
    td_noise = {}
    order = sorted(spec, key=lambda k: spec[k]["group"] != "TD")  # TD first
    for name in order:
        cfg = spec[name]
        partner = None
        if cfg["group"] == "TI" and rho > 0 and td_noise:
            partner = (rho, next(iter(td_noise.values())))
        s, noise = gen_signal(y, cfg["auc"], rng, cfg.get("shift", 0.0), partner)
        if cfg["group"] == "TD":
            td_noise[name] = noise
        df[name] = s
    return df


def simulate_world(n_per_cond=4000, base_acc=0.74, rho=0.0, seed=1,
                   td_auc_src=0.85, ti_auc_src=0.82,
                   cross_td_collapse_auc=0.55, cross_td_shift=2.0,
                   ti_auc_cross=0.80, null_world=False):
    """H1-world (default): cross-script TD shows BOTH pre-declared failure
    modes (one collapsing signal, one shifted signal); TI roughly preserved.
    null_world=True: cross-script behaves exactly like the same-script foil
    (no divergence) -- the falsification scenario."""
    rng = np.random.default_rng(seed)
    src_spec = {
        "td_ocr_conf_value_region": dict(auc=td_auc_src, group="TD"),
        "td_position_agreement":    dict(auc=td_auc_src, group="TD"),
        "ti_seq_logprob_mean":      dict(auc=ti_auc_src, group="TI"),
        "ti_value_agreement":       dict(auc=ti_auc_src, group="TI"),
    }
    foil_spec = {k: dict(v) for k, v in src_spec.items()}  # both transfer
    if null_world:
        cross_spec = {k: dict(v) for k, v in src_spec.items()}
    else:
        cross_spec = {
            # failure mode 1: discrimination collapse
            "td_ocr_conf_value_region": dict(auc=cross_td_collapse_auc, group="TD"),
            # failure mode 2: calibration-only (AUC kept, scale shifted)
            "td_position_agreement":    dict(auc=td_auc_src, shift=cross_td_shift, group="TD"),
            "ti_seq_logprob_mean":      dict(auc=ti_auc_cross, group="TI"),
            "ti_value_agreement":       dict(auc=ti_auc_cross, group="TI"),
        }
    parts = [
        make_condition(n_per_cond, "source", base_acc, src_spec, rng, rho),
        make_condition(n_per_cond, "foil_target", base_acc, foil_spec, rng, rho),
        make_condition(n_per_cond, "cross_target", base_acc, cross_spec, rng, rho),
    ]
    return pd.concat(parts, ignore_index=True)


TD = ["td_ocr_conf_value_region", "td_position_agreement"]
TI = ["ti_seq_logprob_mean", "ti_value_agreement"]


# --------------------------------------------------------------------------
# A. Hand-built ~50-field fixture (deterministic; the design's dry-run set)
# --------------------------------------------------------------------------

def build_fixture(path="synthetic_fields_50.csv"):
    rng = np.random.default_rng(7)
    rows = []
    # 20 source + 15 foil fields: both signal families informative.
    for cond, n in (("source", 20), ("foil_target", 15)):
        for i in range(n):
            y = int(rng.random() < 0.7)
            rows.append(dict(
                field_id=f"{cond[:3]}_{i:03d}", condition=cond,
                stratum="numeral" if i % 2 == 0 else "free_text",
                td_ocr_conf_value_region=1.6 * y + rng.normal(0, 1),
                td_position_agreement=1.6 * y + rng.normal(0, 1),
                ti_seq_logprob_mean=1.4 * y + rng.normal(0, 1),
                ti_value_agreement=1.4 * y + rng.normal(0, 1),
                sig_oracle=y + rng.normal(0, 0.05),   # known AUC ~ 1
                sig_coin=rng.normal(0, 1),            # known AUC ~ 0.5
                is_correct=y))
    # 15 cross-script fields: TD decorrelated+shifted, TI keeps its relation.
    for i in range(15):
        y = int(rng.random() < 0.7)
        rows.append(dict(
            field_id=f"crs_{i:03d}", condition="cross_target",
            stratum="numeral" if i % 2 == 0 else "free_text",
            td_ocr_conf_value_region=rng.normal(0, 1),          # collapsed
            td_position_agreement=1.6 * y + 2.5 + rng.normal(0, 1),  # shifted
            ti_seq_logprob_mean=1.4 * y + rng.normal(0, 1),
            ti_value_agreement=1.4 * y + rng.normal(0, 1),
            sig_oracle=y + rng.normal(0, 0.05),
            sig_coin=rng.normal(0, 1),
            is_correct=y))
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)
    return df


# --------------------------------------------------------------------------
# Validation suite
# --------------------------------------------------------------------------

def main():
    print("=" * 78)
    print("Phase 3 synthetic validation -- all answers known in advance")
    print("=" * 78)

    # ---- V1: AUC known answers (large N) ----
    rng = np.random.default_rng(11)
    n = 40000
    y = (rng.random(n) < 0.74).astype(int)
    s_oracle = y + rng.normal(0, 0.05, n)
    s_coin = rng.normal(0, 1, n)
    s_designed, _ = gen_signal(y, 0.85, rng)
    a1, a2, a3 = (ttm.roc_auc(s_oracle, y), ttm.roc_auc(s_coin, y),
                  ttm.roc_auc(s_designed, y))
    check("V1 AUC known answers",
          a1 > 0.99 and abs(a2 - 0.5) < 0.02 and abs(a3 - 0.85) < 0.01,
          f"oracle={a1:.3f} (exp ~1), coin={a2:.3f} (exp .5), designed={a3:.3f} (exp .85)")

    # ---- V2: perfectly calibrated predictor -> aECE ~ 0; Brier matches ----
    t = rng.uniform(0.05, 0.95, n)
    y2 = (rng.random(n) < t).astype(int)
    ece0 = ttm.adaptive_ece(t, y2)
    br = ttm.brier(t, y2)
    br_theory = float(np.mean(t * (1 - t)))  # E[t(1-t)] for calibrated p=t
    check("V2 calibrated ECE~0 & Brier theory",
          ece0 < 0.01 and abs(br - br_theory) < 0.005,
          f"aECE={ece0:.4f} (exp ~0), Brier={br:.4f} vs theory {br_theory:.4f}")

    # ---- Build the two simulated worlds ----
    world = simulate_world(n_per_cond=4000, rho=0.5, seed=2)
    null_w = simulate_world(n_per_cond=4000, rho=0.5, seed=3, null_world=True)
    table = ttm.per_signal_table(world, TD, TI)
    pd.set_option("display.width", 160)
    cols = ["signal", "group", "condition", "src_auc", "tgt_auc", "gap_auc",
            "src_aece", "tgt_aece", "gap_aece", "cnt_aece"]
    print("\nPer-signal transfer table (PRIMARY analysis), H1-world:")
    print(table[cols].round(3).to_string(index=False))

    # ---- V3: identical-distribution target -> gaps ~ 0 (the foil rows) ----
    foil = table[table["condition"] == "foil_target"]
    check("V3 frozen map, same distribution -> gap ~ 0",
          foil["gap_aece"].abs().max() < 0.03 and foil["gap_auc"].abs().max() < 0.03,
          f"max|gap_aECE|={foil['gap_aece'].abs().max():.3f}, "
          f"max|gap_AUC|={foil['gap_auc'].abs().max():.3f}")

    # ---- V4: failure mode 2 (calibration-only, shifted TD signal) ----
    r = table[(table.signal == "td_position_agreement")
              & (table.condition == "cross_target")].iloc[0]
    check("V4 calibration-only failure separated",
          abs(r["gap_auc"]) < 0.03 and r["gap_aece"] > 0.10 and r["cnt_aece"] > 0.08,
          f"gap_AUC={r['gap_auc']:+.3f} (~0), gap_aECE={r['gap_aece']:+.3f} (>>0), "
          f"M* recovers: cost_of_non_transfer(aECE)={r['cnt_aece']:+.3f}")

    # ---- V5: failure mode 1 (discrimination collapse) ----
    r = table[(table.signal == "td_ocr_conf_value_region")
              & (table.condition == "cross_target")].iloc[0]
    check("V5 discrimination collapse detected",
          r["gap_auc"] < -0.20,
          f"gap_AUC={r['gap_auc']:+.3f} (injected 0.85 -> 0.55)")

    # ---- V6: interaction + bootstrap CI ----
    inter = ttm.gap_diff_and_interaction(table, metric="aece")
    bs = ttm.bootstrap_interaction(world, TD, TI, metric="aece", B=1000, seed=4)
    check("V6a H1-world interaction >0, CI excludes 0",
          inter["interaction"] > 0.05 and bs["ci_lo"] > 0,
          f"I={inter['interaction']:+.3f} "
          f"(gap_diff cross={inter['gap_diff_cross']:+.3f}, "
          f"same={inter['gap_diff_same']:+.3f}), "
          f"95% CI=[{bs['ci_lo']:+.3f},{bs['ci_hi']:+.3f}]")
    tbl_null = ttm.per_signal_table(null_w, TD, TI)
    bs0 = ttm.bootstrap_interaction(null_w, TD, TI, metric="aece", B=1000, seed=5)
    i0 = ttm.gap_diff_and_interaction(tbl_null, metric="aece")["interaction"]
    check("V6b null-world CI covers 0", bs0["ci_lo"] <= 0 <= bs0["ci_hi"],
          f"I={i0:+.3f}, 95% CI=[{bs0['ci_lo']:+.3f},{bs0['ci_hi']:+.3f}]",
          soft=True)

    # ---- V7: matched-pair permutation (position vs value variant) ----
    pm = ttm.matched_pair_permutation(world, "td_position_agreement",
                                      "ti_value_agreement", metric="aece",
                                      n_perm=400, seed=6)
    pm0 = ttm.matched_pair_permutation(null_w, "td_position_agreement",
                                       "ti_value_agreement", metric="aece",
                                       n_perm=400, seed=7)
    check("V7 matched-pair permutation",
          pm["p_value"] < 0.01 and pm0["p_value"] > 0.05,
          f"H1-world p={pm['p_value']:.4f} (exp <.01); "
          f"null p={pm0['p_value']:.3f} (exp >.05)", soft=(pm0["p_value"] <= 0.05))

    # ---- V8: AURC / selective prediction sanity ----
    src = world[world.condition == "source"]
    y_s = src["is_correct"].to_numpy()
    good = src["td_ocr_conf_value_region"].to_numpy()
    coin = np.asarray(np.random.default_rng(8).normal(0, 1, len(y_s)))
    a_good, a_coin = ttm.aurc(good, y_s), ttm.aurc(coin, y_s)
    acc80 = ttm.accuracy_at_coverage(good, y_s, 0.8)
    check("V8 selective-prediction sanity",
          a_good < a_coin and acc80 > y_s.mean() + 0.03,
          f"AURC good={a_good:.3f} < coin={a_coin:.3f}; "
          f"acc@0.8cov={acc80:.3f} > base={y_s.mean():.3f}")

    # ---- V9: 50-field fixture end-to-end dry run ----
    fx = build_fixture()
    fx_table = ttm.per_signal_table(fx, TD, TI)
    fx_inter = ttm.gap_diff_and_interaction(fx_table, metric="aece")
    ok = (len(fx) == 50 and np.isfinite(fx_inter["interaction"])
          and np.isfinite(fx_table["gap_aece"]).all())
    check("V9 fixture (n=50) end-to-end dry run",
          ok, f"50 rows -> full table + I={fx_inter['interaction']:+.3f} "
              "(tiny-N, directional only)")

    # ---- Plots (Phase 3 deliverable: reliability + risk-coverage) ----
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cross = world[world.condition == "cross_target"]
    y_c = cross["is_correct"].to_numpy()
    M_shift = ttm.PlattMap().fit(src["td_position_agreement"], y_s)
    M_ti = ttm.PlattMap().fit(src["ti_seq_logprob_mean"], y_s)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    ttm.reliability_diagram(axes[0], M_ti.predict(cross["ti_seq_logprob_mean"]),
                            y_c, label="TI logprob (frozen M, cross-script)")
    ttm.reliability_diagram(axes[0],
                            M_shift.predict(cross["td_position_agreement"]),
                            y_c, label="TD position (frozen M, cross-script)")
    axes[0].legend(fontsize=8)
    axes[0].set_title("Reliability under frozen map (synthetic H1-world)")
    ttm.risk_coverage_plot(axes[1], {
        "TI logprob (cross)": (cross["ti_seq_logprob_mean"].to_numpy(), y_c),
        "TD ocr-conf (cross, collapsed)":
            (cross["td_ocr_conf_value_region"].to_numpy(), y_c),
        "coin": (np.random.default_rng(9).normal(0, 1, len(y_c)), y_c)})
    axes[1].set_title("Risk-coverage (synthetic H1-world, cross-script)")
    fig.tight_layout()
    fig.savefig("phase3_validation_plots.png", dpi=150)
    print("\nPlots saved -> phase3_validation_plots.png")

    # ---- Summary ----
    print("\n" + "=" * 78)
    fails = [r for r in RESULTS if r[1] == "FAIL"]
    for name, status, _ in RESULTS:
        print(f"  {status:>16}  {name}")
    print(f"\n{len(RESULTS) - len(fails)}/{len(RESULTS)} checks passed"
          + ("" if not fails else f"  -- FAILURES: {[f[0] for f in fails]}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
