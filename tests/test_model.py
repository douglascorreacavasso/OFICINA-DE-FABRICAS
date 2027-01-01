import unittest,copy
from fconstrutor.fixtures import demo_layout,single_station
from fconstrutor.model import validate_layout,propose_layouts,Station
class LayoutTests(unittest.TestCase):
    def test_real_argos_and_sentinela(self):
        l=validate_layout(demo_layout());self.assertEqual(len(l.stations),4);self.assertGreater(l.total_distance(),0)
        from fconstrutor.model import argos_geometry,sentinela_esteiras,validation_backend
        if validation_backend()=="vendor+local":
            self.assertEqual(argos_geometry.inspect({"objects":[]})["scope"],"static_aabb_only")
            self.assertIn("erro",sentinela_esteiras.executar({}))
        else:self.assertEqual(validation_backend(),"local_aabb_dag");self.assertIsNone(argos_geometry);self.assertIsNone(sentinela_esteiras)
    def test_overlap(self):
        d=demo_layout();d["stations"][1]["x"]=1;d["stations"][1]["y"]=1
        with self.assertRaisesRegex(ValueError,"AABB"):validate_layout(d)
    def test_outside(self):
        d=demo_layout();d["stations"][1]["x"]=10
        with self.assertRaisesRegex(ValueError,"área virtual"):validate_layout(d)
    def test_cycle(self):
        d=demo_layout();d["edges"].append({"source":"embalar","target":"classificar","delay":0})
        with self.assertRaisesRegex(ValueError,"DAG"):validate_layout(d)
    def test_duplicate(self):
        d=demo_layout();d["stations"].append(d["stations"][0])
        with self.assertRaisesRegex(ValueError,"repetida"):validate_layout(d)
    def test_link_missing(self):
        d=demo_layout();d["edges"].pop()
        with self.assertRaisesRegex(ValueError,"rota inválida"):validate_layout(d)
    def test_unknown_station(self):
        d=demo_layout();d["edges"][0]["target"]="ghost"
        with self.assertRaises(ValueError):validate_layout(d)
    def test_bool_capacity(self):
        d=demo_layout();d["stations"][0]["capacity"]=True
        with self.assertRaises(ValueError):validate_layout(d)
    def test_unknown_units(self):
        d=demo_layout();d["units"]="real"
        with self.assertRaises(ValueError):validate_layout(d)
    def test_untracked_station(self):
        d=demo_layout();d["routes"]={"lote_civil":["classificar"]}
        with self.assertRaisesRegex(ValueError,"sem rota"):validate_layout(d)
    def test_bad_service(self):
        d=demo_layout();d["stations"][0]["service_distribution"]={"kind":"uniform","min":3,"max":2}
        with self.assertRaises(ValueError):validate_layout(d)
    def test_negative_edge_delay(self):
        d=demo_layout();d["edges"][0]["delay"]=-1
        with self.assertRaises(ValueError):validate_layout(d)
    def test_proposals(self):
        d=demo_layout();before=copy.deepcopy(d);out=propose_layouts(d);self.assertEqual(len(out),3);self.assertEqual(d,before)
        self.assertGreaterEqual(sum(x["valido"] for x in out),2)
        for x in out:
            if x["valido"]:self.assertEqual(validate_layout(x["layout"]).routes,validate_layout(d).routes)
    def test_touch_allowed(self):
        d=demo_layout();d["stations"][1]["x"]=2.6
        self.assertIsNotNone(validate_layout(d))
