import unittest,tempfile,pathlib,json,csv
from fconstrutor.fixtures import single_station
from fconstrutor.simulation import simulate
from fconstrutor.report import write_json,write_csv
class ReportTests(unittest.TestCase):
    def test_exports(self):
        r=simulate(single_station(),[{"time":0,"job_type":"job"}],42,4)
        with tempfile.TemporaryDirectory() as t:
            a=pathlib.Path(t)/"a.json";b=pathlib.Path(t)/"b.csv";write_json(r,a);write_csv(r,b)
            self.assertEqual(json.loads(a.read_text(encoding="utf8")),r)
            with b.open(encoding="utf-8-sig") as f:self.assertEqual(list(csv.DictReader(f))[0]["id"],"s")
