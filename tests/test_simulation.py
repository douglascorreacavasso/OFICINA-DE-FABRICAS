import unittest,math,copy
from fconstrutor.fixtures import demo_layout,single_station,scenario
from fconstrutor.model import validate_layout,propose_layouts
from fconstrutor.simulation import simulate,demand,compare_layouts,analytical_dd1
def arr(times,typ="job"):return [{"time":t,"job_type":typ} for t in times]
class SimTests(unittest.TestCase):
    def test_analytical_known(self):
        times=[0,1,2,4,7];h=15
        r=simulate(single_station(),arr(times),7,h);a=analytical_dd1(times,2,h)
        self.assertEqual(r["states"]["completed"],a["completed"]);self.assertEqual(r["wait_p50"],a["wait_p50"]);self.assertEqual(r["wait_p95"],a["wait_p95"]);self.assertAlmostEqual(r["stations"][0]["utilization"],a["utilization"])
        self.assertEqual(r["states"]["completed"],5);self.assertEqual(r["wait_p50"],1)
    def test_no_queue(self):
        r=simulate(single_station(),arr([0,3,6]),1,10)
        self.assertEqual(r["states"]["completed"],3);self.assertEqual(r["wait_p95"],0);self.assertAlmostEqual(r["stations"][0]["utilization"],.6)
    def test_limit_drops(self):
        r=simulate(single_station(queue=1),arr([0,0,0,0]),1,10)
        self.assertEqual(r["states"]["completed"],2);self.assertEqual(r["states"]["dropped"],2);self.assertEqual(r["stations"][0]["max_queue"],1)
    def test_no_wait_capacity(self):
        r=simulate(single_station(queue=0),arr([0,0]),1,3);self.assertEqual(r["states"]["dropped"],1)
    def test_unavailable(self):
        r=simulate(single_station(capacity=0,queue=2),arr([0,1,2,3]),1,5)
        self.assertEqual(r["states"]["queued"],2);self.assertEqual(r["states"]["dropped"],2);self.assertIsNone(r["stations"][0]["utilization"])
    def test_tie_completion_first(self):
        r=simulate(single_station(queue=0),arr([0,2,4]),1,6);self.assertEqual(r["states"]["completed"],3);self.assertEqual(r["states"]["dropped"],0)
    def test_horizon_partial_service(self):
        r=simulate(single_station(),arr([0,1]),1,1.5)
        self.assertEqual(r["states"]["in_service"],1);self.assertEqual(r["states"]["queued"],1);self.assertAlmostEqual(r["stations"][0]["busy_time"],1.5)
    def test_transit_pending(self):
        d=demo_layout();d["edges"][0]["delay"]=100
        r=simulate(d,arr([0],"lote_civil"),1,10);self.assertEqual(r["states"]["in_transit"],1)
    def test_state_conservation(self):
        r=simulate(demo_layout(),demand(demo_layout(),30,50,7,"variavel",.4),7,30)
        self.assertTrue(all(r["invariants"].values()));self.assertEqual(sum(r["states"].values()),r["arrivals"])
    def test_seed_repro(self):
        d=scenario("variavel");a=demand(d,50,30,3,"variavel")
        r=simulate(d,a,3,50);x=simulate(d,a,3,50);self.assertEqual(r,x)
        self.assertNotEqual(r["event_digest"],simulate(d,a,4,50)["event_digest"])
    def test_no_input_mutation(self):
        d=demo_layout();a=demand(d);before=copy.deepcopy((d,a));simulate(d,a,1,60);self.assertEqual((d,a),before)
    def test_invalid_arrival(self):
        with self.assertRaises(ValueError):simulate(single_station(),arr([100]),1,60)
    def test_bad_seed(self):
        with self.assertRaises(ValueError):simulate(single_station(),arr([0]),True,60)
    def test_unknown_type(self):
        with self.assertRaises(ValueError):simulate(single_station(),arr([0],"x"),1,60)
    def test_empty_input(self):
        r=simulate(single_station(),[],1,60);self.assertEqual(r["arrivals"],0);self.assertIsNone(r["wait_p95"])
    def test_50_seed_scenarios(self):
        for case in ("base","gargalo","indisponivel","variavel"):
            l=scenario(case)
            for seed in range(50):
                with self.subTest(case=case,seed=seed):
                    r=simulate(l,demand(l,45,30,seed,"variavel",1),seed,45)
                    self.assertTrue(all(r["invariants"].values()));self.assertEqual(sum(r["states"].values()),r["arrivals"])
                    if case=="indisponivel":self.assertEqual(r["states"]["completed"],0)
    def test_bottleneck_monotonic_known(self):
        a=arr(list(range(10)));base=simulate(single_station(service_time=1),a,1,10);slow=simulate(single_station(service_time=3),a,1,10)
        self.assertGreater(base["states"]["completed"],slow["states"]["completed"]);self.assertGreater(slow["stations"][0]["max_queue"],base["stations"][0]["max_queue"])
    def test_more_capacity_monotonic_known(self):
        a=arr([0]*8);one=simulate(single_station(capacity=1),a,1,10);two=simulate(single_station(capacity=2),a,1,10);self.assertGreaterEqual(two["states"]["completed"],one["states"]["completed"])
    def test_compare_50_shared_seeds(self):
        d=demo_layout();alt=scenario("capacidade");r=compare_layouts([d,alt],list(range(50)),lambda s:demand(d,50,25,s,"variavel",1.2),50)
        self.assertTrue(r["same_arrivals_per_seed"]);self.assertTrue(r["comparison_eligible"]);self.assertTrue(r["pareto_candidates"]);self.assertEqual(len(r["rows"][0]["results"]),50)
    def test_compare_insufficient(self):
        r=compare_layouts([demo_layout(),scenario("capacidade")],[1],lambda s:demand(demo_layout()),60)
        self.assertFalse(r["comparison_eligible"]);self.assertEqual(r["pareto_candidates"],[])
    def test_compare_invalid_no_completions(self):
        r=compare_layouts([demo_layout(),scenario("indisponivel")],list(range(50)),lambda s:demand(demo_layout(),20,8,s),20)
        self.assertFalse(r["comparison_eligible"])
    def test_layout_alternatives_fair(self):
        d=demo_layout();alts=[x["layout"] for x in propose_layouts(d) if x["valido"]];r=compare_layouts([d,*alts],list(range(50)),lambda s:demand(d,50,20,s,"variavel",1.4),50)
        self.assertTrue(r["same_arrivals_per_seed"]);self.assertTrue(all(x["seeds"]==50 for x in r["rows"]))
