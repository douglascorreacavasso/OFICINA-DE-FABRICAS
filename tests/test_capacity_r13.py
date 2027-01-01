import unittest,copy
from fconstrutor.fixtures import single_station,demo_layout
from fconstrutor.model import capacity_alternative,validate_layout,validation_backend
from fconstrutor.simulation import compare_layouts,demand
class CapacityR13(unittest.TestCase):
    def test_old_pinned_session_replays(self):
        from fconstrutor.session import load_session
        from pathlib import Path
        r,replay,*_=load_session(Path(__file__).resolve().parents[1]/"fixture-session-merge.json")
        self.assertTrue(all(r["invariants"].values()))
    def test_single_factor(self):
        raw=demo_layout();before=copy.deepcopy(raw)
        a=validate_layout(raw).to_dict();b=capacity_alternative(raw,a["stations"][0]["id"])
        self.assertEqual(raw,before)
        self.assertEqual(b["stations"][0]["capacity"],a["stations"][0]["capacity"]+1)
        b["name"]=a["name"];b["stations"][0]["capacity"]-=1
        self.assertEqual(a,b)
    def test_invalid(self):
        with self.assertRaises(ValueError):capacity_alternative(single_station(),"ghost")
        a=single_station(capacity=64)
        with self.assertRaises(ValueError):capacity_alternative(a,a["stations"][0]["id"])
    def test_paired_known(self):
        a=single_station(capacity=1);b=capacity_alternative(a,a["stations"][0]["id"])
        r=compare_layouts([a,b],list(range(50)),lambda seed:[{"time":0,"job_type":"job"}]*8,10)
        d=r["paired_deltas"][0]
        self.assertTrue(r["same_arrivals_per_seed"]);self.assertEqual(d["completed_wins"],50)
        self.assertGreater(d["mean_completed_delta"],0);self.assertEqual(d["completed_losses"],0)
        self.assertEqual(r["validation_backend"],validation_backend())
        self.assertEqual(d["paired_wait_coverage"],50)
    def test_missing_wait_not_zero(self):
        a=single_station(capacity=0);b=capacity_alternative(a,a["stations"][0]["id"])
        r=compare_layouts([a,b],[1,2],lambda seed:[{"time":0,"job_type":"job"}],10)
        d=r["paired_deltas"][0]
        self.assertEqual(d["paired_wait_coverage"],0);self.assertIsNone(d["mean_p95_wait_delta"])
        self.assertFalse(r["comparison_eligible"])
    def test_repeatability_same_demand(self):
        a=demo_layout();b=capacity_alternative(a,a["stations"][0]["id"])
        f=lambda s:demand(a,50,25,s,"variavel",1.2)
        first=compare_layouts([a,b],[1,2,3],f,50);self.assertEqual(first,compare_layouts([a,b],[1,2,3],f,50))
        d=first["paired_deltas"][0]
        self.assertEqual(sum(d[k] for k in ("completed_wins","completed_ties","completed_losses")),3)
if __name__=="__main__":unittest.main()
