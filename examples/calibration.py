"""Two simultaneous questions. Let separate historical repeats decide which to ask."""

import json

from curious.calibration import example
from curious.trail import trail


def run():
    # Synthetic builds. Select the pairings before looking at this week's outcomes.
    past, builds, current = example(22)
    for i, row in enumerate(past["calibration"]):
        # A second metric with only 16/32 matching pairs at each setting.
        row["results"]["cheap"] = (i % 4 >= 2) != (i % 2 == 1 and i % 8 >= 4)
    for row in builds["records"] + current["records"]:
        row["results"]["cheap"] = row["results"]["fast"]

    # Both metrics fit the same two explanations in current work.
    ordinary = trail([builds, current])
    calibrated = trail([past, builds, current])
    return dict(simulated=True, ordinary=ordinary["target"], calibrated=calibrated["target"],
                question=calibrated["question"],
                comparisons={item["target"]: item["comparisons"] for item in calibrated["map"]})


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
