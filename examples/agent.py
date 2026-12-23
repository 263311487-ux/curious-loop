"""Run with python -m examples.agent after checkout, or python examples/agent.py after install."""

from curious.drive import decide


class Agent:
    """A foreground host. Only this host knows where the offers came from."""

    def __init__(self, budget=0.12):
        self.history = []
        self.pending = {}
        self.seen = set()
        self.budget = budget

    def on_result(self, key, context, on_time):
        """Attach to a verified result event. Identical conditions can have different IDs."""
        if key in self.seen:
            return
        if type(on_time) is not bool:
            raise ValueError("A final outcome is required")
        self.seen.add(key)
        self.pending.pop(key, None)
        self.history.append(dict(topic="on_time", context=context.copy(), outcome=on_time))
        self.history = self.history[-64:]

    def offer(self, key, context):
        """Offer an allowed lookup without its hidden outcome."""
        if key not in self.seen:
            self.pending.setdefault(key, dict(topic="on_time", context=context.copy(), cost=0.04))

    def on_idle(self, lookup):
        """Run at most one approved lookup on this host event. No loop or timer."""
        keys = list(self.pending)
        answer = decide(self.history, list(self.pending.values()), self.budget)
        if answer["action"] == "stop":
            return answer
        key = keys[answer["index"]]
        offer = self.pending.pop(key)
        self.budget = round(self.budget - offer["cost"], 8)
        outcome = lookup(key)
        self.on_result(key, offer["context"], outcome)
        return dict(answer, key=key, observed=outcome)


def demo():
    agent = Agent()
    for key in range(16):
        enabled = key % 2 == 0
        agent.on_result(key, dict(direct=enabled, insulated=enabled), enabled)
    agent.offer("F7", dict(direct=False, insulated=False))
    agent.offer("F8", dict(direct=False, insulated=True))
    agent.offer("F9", dict(direct=True, insulated=True))
    agent.offer("F10", dict(direct=True, insulated=False))
    # These synthetic results stay with the host until one ID has been selected.
    receipts = {"F7": False, "F8": False, "F9": True, "F10": True}
    for _ in range(3):
        event = agent.on_idle(receipts.__getitem__)
        print(event)
        if event["action"] == "stop":
            break


if __name__ == "__main__":
    demo()
