from contextlib import redirect_stdout
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO, StringIO
import json
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tools import replay_watch as replay


def archive():
    # Alternating day types. The first high day is the first monitoring day.
    lines = ["dteday,workingday,cnt,temp,casual"]
    for i in range(731):
        day = date(2011, 1, 1) + timedelta(days=i)
        values = "1999,0.499,499" if i < 64 else "2000,0.5,500"
        lines.append(f"{day},{i % 2},{values}")
    csv = "\n".join(lines).encode()
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("day.csv", csv)
    return buf.getvalue(), csv


class WatchReplay(TestCase):
    def test_no_implicit_download_and_both_digests_required(self):
        with patch.object(replay, "urlopen") as download, redirect_stdout(StringIO()):
            replay.main([])
            download.assert_not_called()
            download.return_value = BytesIO(b"changed")
            with self.assertRaisesRegex(ValueError, "ZIP SHA-256"):
                replay.fetch()
            raw, _ = archive()
            download.return_value = BytesIO(raw)
            with patch.object(replay, "ZIP_SHA256", sha256(raw).hexdigest()):
                with self.assertRaisesRegex(ValueError, "day.csv SHA-256"):
                    replay.fetch()

    def test_chronological_thresholds_and_separate_review_batch(self):
        raw, csv = archive()
        review = dict(seen=512, status="reviewed", updates=[
            dict(action="ask", at=96, question="Still high?"),
            dict(action="review", at=112, verdict="persisted"),
        ])
        out = StringIO()
        with (patch.object(replay, "urlopen", return_value=BytesIO(raw)),
              patch.object(replay, "ZIP_SHA256", sha256(raw).hexdigest()),
              patch.object(replay, "CSV_SHA256", sha256(csv).hexdigest()),
              patch.object(replay, "watch", return_value=review) as watch,
              redirect_stdout(out)):
            replay.main(["--public"])
        report = json.loads(out.getvalue())
        self.assertEqual(report["watch"], review)
        events, = watch.call_args.args
        self.assertEqual(len(events), 512)
        self.assertEqual(events[0]["id"], "day_20110101")
        self.assertEqual(events[-1]["id"], "day_20120526")
        self.assertTrue(all(type(x) is bool for event in events for x in event["facts"].values()))
        self.assertEqual(events[63]["facts"], dict(working_day=True, rentals_ge_2000=False,
                                                  temp_ge_half=False, casual_ge_quarter=False))
        self.assertEqual(events[64]["facts"], dict(working_day=False, rentals_ge_2000=True,
                                                  temp_ge_half=True, casual_ge_quarter=True))
        batches = report["batches"]
        self.assertEqual([b["phase"] for b in batches], ["learn", "reference", "monitor", "ask", "review"])
        self.assertEqual([b["last"] for b in batches], [32, 64, 80, 96, 112])
        self.assertEqual(batches[-1]["start"], "2011-04-07")
        self.assertEqual(batches[-1]["end"], "2011-04-22")
        self.assertEqual(batches[-1]["working_day"], dict(days=8, rentals_ge_2000=8))
        self.assertEqual(batches[-1]["equal_days"]["working_day == rentals_ge_2000"], 8)
        self.assertEqual(batches[1]["true_days"]["rentals_ge_2000"], 0)

    def test_silent_replay_does_not_invent_a_review(self):
        row = dict(workingday="0", cnt="1000", casual="200", temp="0.25")
        rows = [dict(row, dteday=(date(2011, 1, 1) + timedelta(days=i)).isoformat()) for i in range(731)]
        with patch.object(replay, "fetch", return_value=rows):
            batches = replay.evaluate_public()["batches"]
        self.assertEqual(len(batches), 29)
        self.assertEqual(batches[-1]["last"], 496)
        self.assertEqual(batches[-1]["phase"], "monitor")

    def test_early_stop_does_not_label_later_days_as_monitored(self):
        for first in (0, 32):
            rows = [
                dict(dteday=(date(2011, 1, 1) + timedelta(days=i)).isoformat(),
                     workingday=str(i % 2), cnt="2500" if i % 4 < 2 else "1000",
                     temp="0.6" if i % 8 < 4 else "0.3", casual="800" if i % 16 < 8 else "0")
                for i in range(512)
            ]
            for row in rows[:first]:
                row["workingday"] = "1"
            with patch.object(replay, "fetch", return_value=rows):
                batches = replay.evaluate_public()["batches"]
            self.assertEqual(batches[-1]["last"], first + 32)
