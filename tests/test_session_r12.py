import json,tempfile,unittest,copy
from pathlib import Path
from fconstrutor.fixtures import single_station
from fconstrutor.model import validate_layout,digest
from fconstrutor.simulation import simulate
from fconstrutor.replay import Tape,item_position
from fconstrutor.scene3d import build_scene
from fconstrutor.session import create_session,restore_session,save_session,load_session,mixed_demand,MAX_BYTES

def merge_layout():
    d=single_station()
    d.update(name="Duas esteiras convergentes",room={"width":10,"height":8},entrada=[0,0],saida=[10,8])
    base=d["stations"][0]
    d["stations"]=[dict(base,id=i,x=x,y=y,service_distribution={"kind":"fixed","value":s},queue_limit=8) for i,x,y,s in (("a",1,1,1),("b",1,5,1),("merge",5,3,2))]
    d["edges"]=[{"source":i,"target":"merge","kind":"esteira_virtual","delay":1} for i in ("a","b")]
    d["routes"]={"alpha":["a","merge"],"beta":["b","merge"]}
    return d

class SessionTest(unittest.TestCase):
    def setUp(self):
        self.d=merge_layout();self.arr=mixed_demand(self.d,20,6,42,"uniforme",.1)
        t=Tape();self.r=simulate(self.d,self.arr,42,20,trace_sink=t);self.q=t.seal(self.d,self.arr,self.r)
        self.c={"yaw":35,"elevation":38,"zoom":1};self.s=create_session(self.q,self.r,3,self.c,"job:1")
    def test_two_belts_and_merge_fifo(self):
        self.assertEqual([a["job_type"] for a in self.arr],["alpha","beta"]*3)
        self.assertEqual(self.q.seek(3)["stations"]["merge"],{"active":[0],"queue":[1,2]})
        self.assertEqual(self.q.seek(4)["stations"]["merge"]["active"],[1])
        self.assertEqual(self.q.seek(20)["counts"]["completed"],6)
        self.assertEqual([e["job"] for e in self.q.actions if e["state"]=="completed"],list(range(6)))
    def test_two_belts_xyz_and_position(self):
        scene=build_scene(self.q.layout,self.q.seek(1.5))
        belts=[m for m in scene["meshes"] if m["kind"]=="belt"]
        self.assertEqual(len(belts),2);self.assertTrue(all(len(set(v[2] for v in m["vertices"]))==2 for m in belts))
        state=self.q.seek(1.5);j=state["jobs"][0];self.assertEqual(j["state"],"in_transit")
        self.assertEqual(item_position(self.q.layout,j,1.5),(3.5,2.5,.28))
    def test_roundtrip_and_remaining(self):
        r,q,t,c,s=restore_session(json.loads(json.dumps(self.s)))
        self.assertEqual(r,self.r);self.assertEqual(q.actions,self.q.actions);self.assertEqual(t,3);self.assertEqual(s,"job:1")
        self.assertEqual(vars(c),self.c)
        for at in (0,1.5,3,4,8,20):
            self.assertEqual(q.seek(at),self.q.seek(at));self.assertEqual(build_scene(q.layout,q.seek(at)),build_scene(self.q.layout,self.q.seek(at)))
    def test_file_roundtrip_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"session.json";save_session(self.s,p);original=p.read_bytes();self.assertEqual(load_session(p)[0],self.r)
            with self.assertRaises(FileExistsError):save_session(self.s,p)
            self.assertEqual(p.read_bytes(),original)
    def test_adulterated_frame_outer_rehashed(self):
        s=copy.deepcopy(self.s);s["proof"]["states"]["completed"]=9;s["checksum"]=digest({k:v for k,v in s.items() if k!="checksum"})
        with self.assertRaises(ValueError):restore_session(s)
    def test_adulterated_route_outer_rehashed(self):
        s=copy.deepcopy(self.s);s["layout"]["routes"]["alpha"]=["b","merge"];s["checksum"]=digest({k:v for k,v in s.items() if k!="checksum"})
        with self.assertRaises(ValueError):restore_session(s)
    def test_stale_result(self):
        r=copy.deepcopy(self.r);r["states"]["completed"]=0
        with self.assertRaises(ValueError):create_session(self.q,r,3,self.c)
    def test_bad_selection(self):
        with self.assertRaises(ValueError):create_session(self.q,self.r,3,self.c,"job:99")
    def test_duplicate_nonfinite_size(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"session.json"
            for raw in (b'{"schema":1,"schema":2}',b'{"time":NaN}',b' '* (MAX_BYTES+1)):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):load_session(p)
    def test_zero_arrivals(self):
        t=Tape();r=simulate(self.d,[],42,10,trace_sink=t);q=t.seal(self.d,[],r)
        self.assertEqual(restore_session(create_session(q,r,0,self.c))[0],r)
if __name__=="__main__":unittest.main()
