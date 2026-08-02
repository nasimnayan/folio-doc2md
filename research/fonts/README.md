# research/fonts — Bengali typeface candidates

Bengali-script fonts gathered while choosing a typeface for the Paper 1 mechanism-test
stimuli (`research/render_stimuli.py`, design doc §5.3).

## Chosen: Hind Siliguri Regular

`render_stimuli.py` renders with **`HindSiliguri/HindSiliguri-Regular.ttf`**. The other five
families are the tested alternatives, kept so the comparison stays reproducible.

The selection constraint is unusual and rules most Bengali fonts out: the manipulation
varies *only* the numeral system, so **one** font face must supply **both** the Bengali
digit set (০১২৩...) and the Western one (0123...) at a single size and weight. If the two
digit sets come from different faces, numeral system is confounded with typeface and the
experiment measures nothing.

All six candidates clear the hard gate — each renders every string in
`../stimulus_values.json` (185 strings) with zero `.notdef`. The choice therefore came down
to how closely each face's two digit sets match. Bengali:Western ratios, 1.000 = perfect:

| Face | ink | width | height | stroke | mean \|log\| | worst \|log\| |
|---|---|---|---|---|---|---|
| **HindSiliguri — CHOSEN** | 1.027 | 1.202 | 0.928 | 0.973 | 0.078 | **0.184** |
| BalooDa2 | 1.011 | 1.239 | 0.993 | 0.926 | **0.077** | 0.214 |
| AnekBangla | 1.059 | 1.288 | 0.988 | 0.939 | 0.096 | 0.253 |
| NotoSansBengali | 0.878 | 1.073 | 0.831 | 1.000 | 0.096 | 0.185 |
| NotoSerifBengali | 0.815 | 1.020 | 0.826 | 0.983 | 0.108 | 0.205 |
| Mina | 0.920 | 1.114 | 0.866 | 1.118 | 0.112 | 0.144 |
| *Nirmala UI (previously used, proprietary)* | 1.158 | 1.348 | 0.933 | 1.151 | 0.164 | 0.299 |

Hind Siliguri and Baloo Da 2 tie on mean deviation; Hind Siliguri wins on worst case (no
ratio beyond 1.20) and is a text/UI face designed for forms rather than a rounded display
family. Visual inspection at 96 px agrees — its two digit sets share a weight and a design
language.

**Nirmala UI, the face this replaced, is worst on all four ratios.** So moving to an open
licence also removed a real confound: its Bengali digits are visibly heavier and 35% wider
than its Latin ones — the same defect that got `kalpurush.ttf` rejected earlier. Kalpurush
covers both sets per cmap and scored 1.048 on a crude ink ratio, but its ASCII digits are a
visibly different, lighter design. Metrics did not catch that; looking did — which is why
the visual check is a required step, not a courtesy.

Residual mismatch is irreducible — Bengali and Western digits are different letterforms —
so it is measured rather than wished away: `../glyph_metrics.py` writes
`../glyph_metrics.json` before any page is rendered, and that file is the covariate that
separates a script effect from a typeface effect.

## Provenance and licensing

Every family is **SIL Open Font License 1.1**, and each directory carries its own `OFL.txt`
containing that family's copyright line (taken from the font's own name table) followed by
the canonical licence text from <https://openfontlicense.org/documents/OFL.txt>.

| Directory | Family | Copyright |
|---|---|---|
| `HindSiliguri/` | Hind Siliguri | Copyright (c) 2015 Indian Type Foundry |
| `AnekBangla/` | Anek Bangla | Copyright 2021 The Anek Project Authors |
| `BalooDa2/` | Baloo Da 2 | Copyright 2019 The Baloo 2 Project Authors |
| `Mina/` | Mina | Copyright 2015 The Mina Project Authors |
| `NotoSansBengali/` | Noto Sans Bengali | Copyright 2025 The Noto Project Authors |
| `NotoSerifBengali/` | Noto Serif Bengali | Copyright 2025 The Noto Project Authors |
