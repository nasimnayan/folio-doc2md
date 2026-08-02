# research/fonts — Bengali typeface candidates

Bengali-script fonts gathered while choosing a typeface for the Paper 1 mechanism-test
stimuli (`research/render_stimuli.py`, design doc §5.3).

## Status: NONE of these is currently used

The stimulus generator renders with **Nirmala UI** (`C:/Windows/Fonts/Nirmala.ttc`, face 0),
a system font, not with anything in this directory. The selection constraint is unusual and
rules most Bengali fonts out: the manipulation varies *only* the numeral system, so one font
face must supply **both** the Bengali digit set (০১২৩...) and the Western one (0123...) at a
single size and weight. If the two digit sets come from different faces, numeral system is
confounded with typeface and the experiment measures nothing. Nirmala UI is a unified
Indic+Latin family and satisfies this; a Bengali-only face cannot.

These files are kept as the audit trail of that search, and as candidates should the
stimuli ever need to be regenerated on a machine without Nirmala UI — but any replacement
must be re-checked against the both-digit-sets-one-face constraint first. See the FONT
section of `render_stimuli.py`'s module docstring for how kalpurush was rejected: it passed
a crude ink-density metric and still failed visual inspection, because its ASCII digits are
a visibly different design from its Bengali digits.

## Provenance and licensing

| File | Family | Upstream |
|---|---|---|
| `AnekBangla-Regular.ttf` | Anek Bangla | Google Fonts / Ek Type |
| `BalooDa2-Regular.ttf` | Baloo Da 2 | Google Fonts / Ek Type |
| `HindSiliguri-Regular.ttf` | Hind Siliguri | Google Fonts / Indian Type Foundry |
| `Mina-Regular.ttf` | Mina | Google Fonts |
| `NotoSansBengali-Regular.ttf` | Noto Sans Bengali | Google Noto |
| `NotoSerifBengali-Regular.ttf` | Noto Serif Bengali | Google Noto |

All six are distributed upstream under the **SIL Open Font License 1.1**, which permits
redistribution but **requires the licence text to travel with the fonts**.

> **Outstanding — these six files are currently redistributed without the licence text the
> OFL requires.** They are committed to a branch that is pushed to a public remote, so this is
> a present defect, not a future one. Fix: add `OFL.txt` for each family, copied from its
> upstream release. Until that is done the directory is out of compliance with OFL 1.1 §
> "Copyright Notice and Licence must be distributed with the fonts", even though the fonts
> themselves are freely redistributable and none is currently used by any script here.
