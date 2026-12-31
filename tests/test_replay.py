import unittest,tempfile,pathlib,json,copy,math
from fconstrutor.fixtures import demo_layout,scenario,single_station
from fconstrutor.simulation import simulate,demand
from fconstrutor.replay import Tape,Replay,Camera,item_position
from fconstrutor.scene3d import build_scene,obj_text,export_scene
class ReplayTests(unittest.TestCase):
    def prepare(self,layout=None,arr=None,h=40,seed=42):
        d=layout or demo_layout();a=arr if arr is not None else demand(d,h,20,seed,interval=.8)
        tape=Tape();r=simulate(d,a,seed,h,trace_sink=tape);q=tape.seal(d,a,r)
        return d,a,r,q,tape
    def test_parity_four_scenarios(self):
        for name in ('base','gargalo','variavel','capacidade','indisponivel'):
            d,a,r,q,t=self.prepare(scenario(name));self.assertEqual(r,simulate(d,a,42,40));self.assertEqual(q.final_counts,r['states'])
    def test_final_station_exact(self):
        _,_,r,q,_=self.prepare();f=q.seek(40)
        for s in r['stations']:
            self.assertEqual(len(f['stations'][s['id']]['queue']),s['queued']);self.assertEqual(len(f['stations'][s['id']]['active']),s['in_service'])
    def test_replay_backward(self):
        _,_,_,q,_=self.prepare();a=q.seek(11.3);q.seek(33);self.assertEqual(a,q.seek(11.3))
    def test_fifo_exact_ids(self):
        d=single_station(queue=3,service_time=5);a=[{'time':0,'job_type':'job'} for _ in range(4)]
        _,_,_,q,_=self.prepare(d,a,20);f=q.seek(0)
        self.assertEqual(f['stations']['s']['active'],[0]);self.assertEqual(f['stations']['s']['queue'],[1,2,3]);self.assertEqual(q.seek(5)['stations']['s']['active'],[1])
    def test_drop_ids(self):
        d=single_station(queue=0);a=[{'time':0,'job_type':'job'} for _ in range(3)]
        _,_,_,q,_=self.prepare(d,a,10);f=q.seek(0);self.assertEqual(f['counts']['dropped'],2);self.assertEqual(f['jobs'][1]['state'],'dropped')
    def test_zero_capacity(self):
        d=single_station(capacity=0,queue=2);a=[{'time':0,'job_type':'job'} for _ in range(3)]
        _,_,_,q,_=self.prepare(d,a,10);f=q.seek(10);self.assertEqual(f['counts']['queued'],2);self.assertEqual(f['counts']['dropped'],1)
    def test_transit_position(self):
        _,_,_,q,t=self.prepare();e=next(x for x in t.actions if x['state']=='in_transit' and x['until']>x['t'])
        f=q.seek((e['t']+e['until'])/2);job=f['jobs'][e['job']];self.assertEqual(job['state'],'in_transit')
        p=item_position(q.layout,job,f['time']);a=q.layout.station_by_id[e['station']];b=q.layout.station_by_id[e['destination']]
        self.assertAlmostEqual(p[0],(a.x+a.width/2+b.x+b.width/2)/2);self.assertAlmostEqual(p[1],(a.y+a.height/2+b.y+b.height/2)/2)
    def test_digest_stable(self):
        d,a,r,q,t=self.prepare();self.assertEqual(q.digest,Replay(d,a,r,t.actions).digest)
    def test_tampered_layout(self):
        d,a,r,q,t=self.prepare();d['name']='alterado'
        with self.assertRaises(ValueError):Replay(d,a,r,t.actions)
    def test_tampered_event(self):
        d,a,r,q,t=self.prepare();a2=copy.deepcopy(t.actions);a2[0]['station']='fora'
        with self.assertRaises(ValueError):Replay(d,a,r,a2)
    def test_missing_event(self):
        d,a,r,q,t=self.prepare()
        with self.assertRaises(ValueError):Replay(d,a,r,t.actions[:-1])
    def test_budget(self):
        d=demo_layout();a=demand(d,30,12);t=Tape(1);r=simulate(d,a,42,30,trace_sink=t);self.assertTrue(t.overflow);self.assertIsNone(t.seal(d,a,r));self.assertEqual(r,simulate(d,a,42,30))
    def test_empty_demand(self):
        d,a,r,q,t=self.prepare(demo_layout(),[],12);self.assertEqual(q.seek(12)['counts']['completed'],0);self.assertFalse(t.actions)
    def test_camera_true_z(self):
        c=Camera();self.assertNotEqual(c.project((1,1,0),(0,0),10,(300,200)),c.project((1,1,1),(0,0),10,(300,200)));self.assertNotEqual(c.project((1,2,0),(0,0),10,(300,200)),c.rotate(90).project((1,2,0),(0,0),10,(300,200)))
    def test_scene_identity(self):
        _,_,_,q,_=self.prepare();f=q.seek(9);s=build_scene(q.layout,f)
        self.assertEqual(s['replay_sha'],q.digest);self.assertEqual(s['time'],9);self.assertEqual(s['counts'],f['counts'])
        for m in s['meshes']:
            self.assertTrue(all(len(v)==3 and all(math.isfinite(x) for x in v) for v in m['vertices']))
            if m['kind']=='job':self.assertEqual(m['meta']['state'],f['jobs'][m['meta']['job']]['state'])
            if m['kind']=='station':self.assertEqual(m['meta']['queue_ids'],f['stations'][m['meta']['station']]['queue'])
    def test_obj_and_json(self):
        _,_,_,q,_=self.prepare();s=build_scene(q.layout,q.seek(10));txt=obj_text(s)
        v=[x for x in txt.splitlines() if x.startswith('v ')];faces=[x for x in txt.splitlines() if x.startswith('f ')]
        self.assertEqual(len(v),sum(len(m['vertices']) for m in s['meshes']));self.assertTrue(all(1<=int(i)<=len(v) for f in faces for i in f.split()[1:]))
        with tempfile.TemporaryDirectory() as t:
            p=pathlib.Path(t)/'scene.obj';export_scene(s,p);self.assertEqual(p.read_text(),txt);self.assertEqual(json.loads(p.with_suffix('.scene.json').read_text())['replay_sha'],q.digest)
            with self.assertRaises(ValueError):export_scene(s,p)
if __name__=='__main__':unittest.main()

