import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from measure import load, report


class MeasurementContractTest(unittest.TestCase):
    def setUp(self):
        self.fixture=Path(__file__).with_name("synthetic-leads.csv")

    def test_fixture_is_reproducible_and_disclosed(self):
        rows,metadata=load(self.fixture)
        self.assertEqual(metadata["duplicate_rows"],5)
        self.assertEqual(len(rows),567)
        first=report(rows,metadata)
        second=report(rows,metadata)
        self.assertEqual(first,second)
        self.assertIn("synthetic",first["data_classification"])
        self.assertLess(first["bootstrap_95_percent_interval_pp"][0],0)

    def test_conflicting_duplicate_fails_closed(self):
        with self.fixture.open(newline="") as stream:
            reader=csv.DictReader(stream)
            rows=list(reader)
            fields=reader.fieldnames
        bad=rows[0].copy()
        bad["booked"]="1" if bad["booked"]=="0" else "0"
        # Preserve the booking invariant so this targets duplicate detection.
        if bad["booked"]=="1":bad["qualified"]="1"
        rows.append(bad)
        with TemporaryDirectory() as folder:
            path=Path(folder)/"bad.csv"
            with path.open("w",newline="") as out:
                writer=csv.DictWriter(out,fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
                load(path)


if __name__=="__main__":
    unittest.main()
