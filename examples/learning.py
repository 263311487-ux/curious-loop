"""Feed completed checks back into a host's next decision. All state is local to this run."""

from curious.drive import decide
from curious.learning import forecast_pair


def simulate(fast_a=True, fast_b=False):
    """Present the same opportunities over three rounds on independent projects."""
    results = {"A": fast_a, "B": fast_b}
    lessons = []
    for t in range(1, 4):
        history = [dict(topic=topic, context=dict(cache=x, batch=x), outcome=x)
                   for topic in ("A", "B") for x in (True, False) * 8]
        offers = [dict(topic=topic, context=dict(cache=True, batch=False), cost=0.04)
                  for topic in ("A", "B")]
        # Preselect fresh IDs and contexts for both possible choices.
        feedback = {k: {f"next_{k}_{t}": dict(cache=False, batch=True)} for k in results}
        choice = decide(history, offers, budget=0.04, experience=dict(round=t, lessons=lessons[-64:]))
        if choice["action"] == "stop":
            yield t, "stop", choice["reason"]
            continue
        offer = offers[choice["index"]]
        topic = offer["topic"]
        yield t, topic, choice["learning"][topic]
        if t == 3:
            break  # Only show the next question. No third check is authorized.
        # Only the selected result is revealed. Caching alone was fast on both lines.
        checked = dict(topic=topic, context=offer["context"], outcome=True)
        samples = forecast_pair(history, checked, feedback[topic])
        # In a live host, wait for verified outcomes on these exact new cases.
        for sample in samples:
            sample["outcome"] = results[topic]
        lessons.append(dict(round=t, topic=topic, check_id=f"check_{t}", samples=samples))


if __name__ == "__main__":
    for a, b in [(True, False), (False, True)]:
        print(f"New job ran fast on A={a}, B={b}")
        for event in simulate(a, b):
            print(*event)
