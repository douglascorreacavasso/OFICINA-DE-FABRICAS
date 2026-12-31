"""Prova quantitativa reproduzível, só fixtures; grava relatório na pasta do programa."""
from pathlib import Path
import json
from statistics import fmean
from fconstrutor.fixtures import demo_layout,scenario,single_station
from fconstrutor.simulation import simulate,demand,compare_layouts,analytical_dd1
from fconstrutor.model import propose_layouts
def run():
    base=demo_layout();seeds=list(range(50));results={}
    for name in ("base","gargalo","indisponivel","variavel"):
        l=scenario(name);rr=[simulate(l,demand(l,60,40,s,"variavel",1.2),s,60) for s in seeds]
        results[name]={"seeds":len(rr),"mean_completed":fmean(t["states"]["completed"] for t in rr),"mean_dropped":fmean(t["states"]["dropped"] for t in rr),"all_invariants":all(all(t["invariants"].values()) for t in rr),"event_digests":[x["event_digest"] for x in rr]}
    alts=[r["layout"] for r in propose_layouts(base) if r["valido"]];cmp=compare_layouts([base,*alts,scenario("capacidade")],seeds,lambda s:demand(base,60,40,s,"variavel",1.2),60)
    times=[0,1,2,4,7];analytic=analytical_dd1(times,2,15);calc=simulate(single_station(),[{"time":t,"job_type":"job"} for t in times],7,15)
    equality=calc["states"]["completed"]==analytic["completed"] and calc["wait_p50"]==analytic["wait_p50"] and calc["wait_p95"]==analytic["wait_p95"] and abs(calc["stations"][0]["utilization"]-analytic["utilization"])<1e-10
    assert equality and all(x["all_invariants"] for x in results.values()) and cmp["same_arrivals_per_seed"]
    summary={"schema":"fconstrutor.qa/1","fixture_only":True,"scenario_50seeds":results,"comparison_50seeds":cmp,"analytical":{"oracle":analytic,"simulation":{"completed":calc["states"]["completed"],"wait_p50":calc["wait_p50"],"wait_p95":calc["wait_p95"],"utilization":calc["stations"][0]["utilization"]},"match":equality},"scope":"nenhuma planta real, nenhum equipamento comandado"}
    output=Path(__file__).resolve().parent/"evidencias"/"QA-SIMULACAO.json";output.parent.mkdir(exist_ok=True);output.write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(json.dumps({"scenario_50seeds":{k:{a:b for a,b in v.items() if a!="event_digests"} for k,v in results.items()},"comparison":{"seeds":len(cmp["seeds"]),"pareto":cmp["pareto_candidates"],"layouts":[{k:v for k,v in r.items() if k!="results"} for r in cmp["rows"]]},"analytical_match":equality},ensure_ascii=False,indent=2))
if __name__=="__main__":run()
