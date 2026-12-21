from datetime import datetime, timezone
from unittest import TestCase

from curious import engine, interests


NOW = datetime(2026, 3, 2, tzinfo=timezone.utc)


def lead(key, text, **fields):
    return {**engine.open_lead(text, "notes.md:1", text), "id": key, **fields}


def vote(parent, outcome, saved_at=NOW.isoformat()):
    return {"parent": parent, "outcome": outcome, "saved_at": saved_at}


class TestTopics(TestCase):
    def test_normalized_once_across_both_fields(self):
        row = lead("a", "What changed? #Latency (#cold-start), #p95_ms",
                   observation="待验证：＃时延、#ＬＡＴＥＮＣＹ #时延。")
        self.assertEqual(interests.topics(row), ["cold-start", "latency", "p95_ms", "时延"])

    def test_no_inference_from_other_text_or_references(self):
        row = lead("a", "Latency #123 ##Heading x#fragment /#section [jump](#link)",
                   evidence="#evidence", prediction="#estimate", next="#action",
                   steps=[{"detail": "#detail"}], source="#private.md")
        self.assertEqual(interests.topics(row), [])
        self.assertEqual(interests.topics(lead("b", "#topic", status="revised")), [])

    def test_inquiry_metric_matches_a_tag_even_after_a_failed_prediction(self):
        row = lead("a", "#Control + #latency", kind="inquiry", status="counterexample",
                   test={"metric": "Latency", "left": "#group"})
        self.assertEqual(interests.topics(row), ["control", "latency"])
        row["test"] = {"metric": "Time to first byte"}
        self.assertIn("time to first byte", interests.topics(row))
        row["test"] = {"metric": ["malformed"]}
        self.assertEqual(interests.topics(row), ["control", "latency"])


class TestProfile(TestCase):
    def test_only_explicit_votes_on_known_leads(self):
        leads = [lead("a", "#unrated"), lead("b", "#maybe"), lead("c", "Plain question")]
        reviews = [vote("b", "unclear"), vote("missing", "useful"),
                   {**vote("c", "useful"), "result": "#review"}]
        self.assertEqual(interests.profile(leads, reviews, NOW), [])

    def test_decay_uses_review_time_and_keeps_counts(self):
        leads = [lead("a", "#Latency #latency", saved_at="2024-01-01"),
                 lead("b", "#latency #cost"), lead("c", "#cost")]
        reviews = [vote("b", "dismissed", "2026-01-01T00:00:00Z"),
                   vote("c", "dismissed"), vote("a", "useful", "2026-01-31T08:00:00+08:00")]
        self.assertEqual(interests.profile(leads, reviews, NOW), [
            {"topic": "latency", "score": 0.25, "useful": 1, "dismissed": 1, "updated": "2026-01-31"},
            {"topic": "cost", "score": -1.25, "useful": 0, "dismissed": 2, "updated": "2026-03-02"},
        ])

    def test_legacy_missing_or_future_timestamps(self):
        leads = [lead("a", "#old", saved_at="2026-02-15"), lead("b", "#unknown"),
                 lead("c", "#future")]
        reviews = [vote("a", "useful", "invalid"), {"parent": "b", "outcome": "dismissed"},
                   vote("c", "useful", "2099-01-01")]
        self.assertEqual(interests.profile(leads, reviews, NOW), [
            {"topic": "future", "score": 1.0, "useful": 1, "dismissed": 0, "updated": "2026-03-02"},
            {"topic": "old", "score": 0.7071, "useful": 1, "dismissed": 0, "updated": "2026-02-15"},
            {"topic": "unknown", "score": 0.0, "useful": 0, "dismissed": 1, "updated": ""},
        ])

    def test_affinity_averages_unique_tags_and_limits_influence(self):
        scores = [{"topic": "a", "score": 0.75}, {"topic": "b", "score": -0.25},
                  {"topic": "c", "score": 8}, {"topic": "d", "score": -6}]
        for question, expected in [("#a #A #b", 0.25), ("#a #new", 0.375), ("plain", 0.0),
                                   ("#c", 1.0), ("#d", -1.0)]:
            self.assertEqual(interests.affinity(lead("x", question), scores), expected)

    def test_metric_review_guides_future_notes(self):
        measured = lead("a", "Difference in the table?", kind="inquiry",
                        status="measured", test={"metric": "Latency"})
        profile = interests.profile([measured], [vote("a", "useful")], NOW)
        row, = engine.leads("- [ ] #latency What about weekends?", "other.md")
        self.assertEqual(interests.affinity(row, profile), 1.0)
