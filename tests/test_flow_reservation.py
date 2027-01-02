import random, unittest
from fconstrutor.flow_reservation import reserve_transfers
class ReservationTests(unittest.TestCase):
    def test_full_buffer_retains_and_recovers(self):
        limits={"a":5,"b":2,"c":5}; stock={"a":4,"b":2,"c":0}
        transfers=[("a","b",4),("b","c",2)]
        r=reserve_transfers(stock,limits,transfers)
        self.assertEqual(r["stock"],{"a":4,"b":0,"c":2})
        self.assertEqual(r["deferred"],4)
        s=reserve_transfers(r["stock"],limits,transfers,cursor=r["cursor"])
        self.assertEqual(s["stock"],{"a":2,"b":2,"c":2})
    def test_parallel_convergence_no_duplication(self):
        r=reserve_transfers({"a":3,"b":3,"c":0},{"a":3,"b":3,"c":3},[("a","c",3),("b","c",3)])
        self.assertEqual([x["moved"] for x in r["transfers"]],[2,1])
        self.assertEqual(sum(r["stock"].values()),6)
    def test_split_never_spends_inventory_twice(self):
        r=reserve_transfers({"a":3,"b":0,"c":0},{"a":3,"b":3,"c":3},[("a","b",3),("a","c",3)])
        self.assertEqual(r["stock"],{"a":0,"b":2,"c":1})
    def test_round_robin_next_tick(self):
        stock={"a":3,"b":3,"c":0};limits={"a":3,"b":3,"c":1};pairs=[("a","c",3),("b","c",3)]
        r=reserve_transfers(stock,limits,pairs)
        s=reserve_transfers(stock,limits,pairs,cursor=r["cursor"])
        self.assertEqual([x["moved"] for x in r["transfers"]],[1,0])
        self.assertEqual([x["moved"] for x in s["transfers"]],[0,1])
    def test_no_new_arrival_reused(self):
        r=reserve_transfers({"a":2,"b":0,"c":0},{"a":2,"b":2,"c":2},[("a","b",2),("b","c",2)])
        self.assertEqual(r["stock"],{"a":0,"b":2,"c":0})
    def test_invalid_inputs(self):
        for args in [({"a":True},{"a":1},[]),({"a":2},{"a":1},[]),({"a":0},{"a":1},[("a","a",1)]),
                     ({"a":1,"b":0},{"a":1,"b":1},[("a","b",1),("a","b",1)]),
                     ({"a":1,"b":0},{"a":1,"b":1},[("a","b",-1)])]:
            with self.assertRaises(ValueError):reserve_transfers(*args)
    def test_no_edges(self):
        self.assertEqual(reserve_transfers({"a":2},{"a":5},[])["stock"],{"a":2})
    def test_500_random_conservation_and_replay(self):
        rng=random.Random(91)
        for _ in range(500):
            ids=["a","b","c","d"]
            limits={k:rng.randrange(9) for k in ids}
            stock={k:rng.randrange(limits[k]+1) for k in ids}
            edges=[(a,b,rng.randrange(8)) for i,a in enumerate(ids) for b in ids[i+1:]]
            before=dict(stock); result=reserve_transfers(stock,limits,edges)
            self.assertEqual(stock,before)
            self.assertEqual(result,reserve_transfers(stock,limits,edges))
            self.assertEqual(sum(result["stock"].values()),sum(stock.values()))
            for k in ids:
                self.assertLessEqual(sum(x["moved"] for x in result["transfers"] if x["source"]==k),stock[k])
                self.assertLessEqual(sum(x["moved"] for x in result["transfers"] if x["target"]==k),limits[k]-stock[k])
                self.assertTrue(0<=result["stock"][k]<=limits[k])
            self.assertEqual(result["moved"]+result["deferred"],sum(e[2] for e in edges))
if __name__=="__main__": unittest.main()
