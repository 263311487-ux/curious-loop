"""Replay bundled examples with the same checks used for user-supplied CSVs."""

from fractions import Fraction
from importlib.resources import files

from . import engine, experiment, followup


def _stones():
    csv = files("curious").joinpath("data").joinpath("stones.csv").read_text(encoding="utf8")
    finding, = experiment.discover(csv, "curious/data/stones.csv")
    counts = finding["counts"]
    totals = {name: sum(cell["trials"] for cell in groups.values())
              for name, groups in counts.items()}
    successes = {name: sum(cell["successes"] for cell in groups.values())
                 for name, groups in counts.items()}
    mix = " · ".join(f"{name} {groups['Small']['trials']}/{totals[name]}"
                     for name, groups in counts.items())
    pooled = " · ".join(f"{name} {successes[name]}/{total}" for name, total in totals.items())
    finding.update(
        question="Does PCNL still have the higher observed success rate at a 50/50 stone-size mix?",
        observation=(f"Two historical treatment arms cover {sum(totals.values())} of 1,052 patients. "
                     "Success at three months meant stone-free or reduced to under 2 mm. "
                     + finding["steps"][0]["detail"]),
        prediction="The pooled ordering will hold when small and large stones count equally.",
        evidence=("The ordering reverses within both sizes. " + finding["steps"][2]["detail"]),
        next="Could any shared mix of small and large stones restore the pooled ordering?",
    )
    finding["steps"][:1] = [
        {"label": "Pooled successes", "detail": pooled},
        {"label": "Small stones in each arm", "detail": mix},
    ]
    finding["steps"].extend([
        {"label": "Scope", "detail": "These observational counts support no causal conclusion "
                                      "or medical advice."},
        {"label": "Counts", "detail": "Nickerson & Brown (2019), Table 2, "
                                       "https://doi.org/10.1186/s12982-019-0087-0"},
        {"label": "Study", "detail": "Charig et al. (1986), https://doi.org/10.1136/bmj.292.6524.879"},
    ])
    return finding


def _stone_mix(check, counts):
    # Keep the exact bounds in the receipt. Only round the explanation.
    low, high = (float(Fraction(check["bounds_pp"][key])) for key in ("lower", "upper"))
    smallest = min(cell["trials"] for groups in counts.values() for cell in groups.values())
    check["steps"][0]["detail"] = (f"Open surgery minus PCNL in percentage points, "
                                    f"large stones {low:.2f}, small stones {high:.2f}.")
    check["steps"][2]["detail"] = (f"The smallest subgroup has {smallest} patients. "
                                    "The bounds describe these observed rates only. "
                                    "Sampling uncertainty remains.")
    check.update(
        question="Can a shared stone-size mix put PCNL back ahead?",
        observation="The pooled ordering reverses within both stone sizes.",
        prediction="The ordering within each size will hold for every shared mix.",
        evidence=(f"No. The observed rate for open surgery exceeds the PCNL rate by about "
                  f"{low:.2f} to {high:.2f} percentage points across all shared mixes."),
        next="Check how patients were assigned to treatment. These rates cannot guide medical care.",
    )


def replay(case, loop):
    if case == "stones":
        finding = _stones()
    else:
        csv = ("variant,group,successes,trials\nAtlas,Easy,81,90\nAtlas,Hard,2,10\n"
               "Birch,Easy,10,10\nBirch,Hard,27,90\n")
        finding, = experiment.discover(csv, "synthetic/results.csv")
    rows = engine.select([finding], 1)
    if loop:
        check = followup.investigate(rows[0])
        if case == "stones":
            _stone_mix(check, finding["counts"])
        rows.extend(engine.select([check], 1))
        if followup.investigate(rows[-1]) is not None:
            raise ValueError("Expected the bundled mix check to be terminal.")
    return rows
