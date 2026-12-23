"""Attach one question and one review to verified result events. No timer or model."""

from csv import DictReader
from importlib.resources import files
import json
from random import Random

from curious.notice import notice


class Observer:
    """One bounded investigation. Use independent event IDs from the host."""

    def __init__(self, size=250):
        if type(size) is not int or not 40 <= size <= 4096:
            raise ValueError("Choose a batch size from 40 to 4096 before the first event")
        self.size = size
        self.seen = set()
        self.pending = []
        self.original = None
        self.done = False

    def on_result(self, event_id, record):
        """Only a full batch can interrupt the host. Ignore replays and later events."""
        if self.done or event_id in self.seen:
            return None
        self.seen.add(event_id)
        self.pending.append(dict(record))
        if len(self.pending) < self.size:
            return None
        batch, self.pending = self.pending, []
        self.done = True
        if self.original is None:
            result = notice(batch)
            if result["action"] == "ask":
                self.original = batch
                self.done = False
            return result
        return notice(self.original, batch)


def replay():
    """A fixed shuffle for illustration. These are two runs on the same tasks."""
    source = files("curious").joinpath("data").joinpath("swebench.csv")
    with source.open(encoding="utf8", newline="") as stream:
        events = list(DictReader(stream))
    Random(0).shuffle(events)
    host = Observer()
    for row in events:
        result = host.on_result(row.pop("task"), row)
        if result is not None:
            yield result


if __name__ == "__main__":
    for message in replay():
        print(json.dumps(message))
