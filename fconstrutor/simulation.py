"""Núcleo de eventos discretos: nenhuma ação externa ou equipamento."""
from collections import deque
from dataclasses import dataclass,field
from heapq import heappush,heappop
from random import Random
from statistics import fmean,stdev
import math,hashlib,json
from .model import Arrival,Layout,validate_layout,number,integer,digest,validation_backend
def quantile(values,p):
    if not values:return None
    a=sorted(values);i=(len(a)-1)*p;l=int(i);f=i-l
    return a[l] if l+1==len(a) else a[l]+f*(a[l+1]-a[l])
def _rng(seed,job,station):return Random(int.from_bytes(hashlib.sha256(f"{seed}:{job}:{station}".encode()).digest()[:16],"big"))
def duration(spec,seed,job,station):
    r=_rng(seed,job,station);kind=spec["kind"]
    if kind=="fixed":return spec["value"]
    if kind=="uniform":return r.uniform(spec["min"],spec["max"])
    return max(1e-9,r.expovariate(1/spec["mean"]))
@dataclass
class Resource:
    capacity:int;limit:int
    queue:deque=field(default_factory=deque);active:dict=field(default_factory=dict)
    last:float=0;busy_area:float=0;queue_area:float=0;max_queue:int=0
    arrived:int=0;started:int=0;finished:int=0;dropped:int=0
    waits:list=field(default_factory=list)
    def touch(self,t):
        if t<self.last-1e-9:raise AssertionError("tempo retrocedeu")
        dt=t-self.last;self.busy_area+=dt*len(self.active);self.queue_area+=dt*len(self.queue);self.last=t
def validate_arrivals(arrivals,layout,horizon):
    if not isinstance(arrivals,(list,tuple)) or len(arrivals)>10000:raise ValueError("até 10000 chegadas")
    out=[]
    for x in arrivals:
        a=Arrival.from_dict({"time":x.time,"job_type":x.job_type}) if isinstance(x,Arrival) else Arrival.from_dict(x)
        if a.time>horizon or a.job_type not in layout.routes:raise ValueError("chegada fora do horizonte/rota desconhecida")
        out.append(a)
    return out
def simulate(layout,arrivals,seed=42,horizon=60,*,trace_sink=None):
    lay=validate_layout(layout);seed=integer(seed,"semente",0,2**32-1);horizon=number(horizon,"horizonte virtual",1e-6)
    arr=validate_arrivals(arrivals,lay,horizon);by=lay.station_by_id;rs={k:Resource(s.capacity,s.queue_limit) for k,s in by.items()}
    jobs={i:{"type":a.job_type,"route":lay.routes[a.job_type],"index":0,"arrival":a.time,"state":"scheduled","wait":0.0,"service":0.0,"transit":0.0,"final":None} for i,a in enumerate(arr)}
    heap=[];counter=0;processed=0;trace=hashlib.sha256();observations=[]
    def push(time,priority,kind,jid,station,from_time=None):
        nonlocal counter
        counter+=1;heappush(heap,(time,priority,counter,kind,jid,station,from_time))
    for i,a in enumerate(arr):push(a.time,2,"arrival",i,jobs[i]["route"][0])
    def emit(t,jid,station,state,**kw):
        if trace_sink is not None:trace_sink({"t":t,"job":jid,"station":station,"state":state,"index":jobs[jid]["index"],**kw})
    def start(jid,station,entry,t):
        r=rs[station];j=jobs[jid]
        if len(r.active)>=r.capacity:raise AssertionError("capacidade excedida")
        wait=t-entry;r.started+=1;r.waits.append(wait);j["wait"]+=wait;j["state"]="in_service"
        d=duration(by[station].service_distribution,seed,jid,station)
        r.active[jid]=t;push(t+d,0,"finish",jid,station,t)
        emit(t,jid,station,"in_service",until=t+d)
    def enter(jid,station,t):
        r=rs[station];r.touch(t);r.arrived+=1;j=jobs[jid]
        if len(r.active)<r.capacity:start(jid,station,t,t)
        elif len(r.queue)<r.limit:
            r.queue.append((jid,t));r.max_queue=max(r.max_queue,len(r.queue));j["state"]="queued"
            emit(t,jid,station,"queued")
        else:
            r.dropped+=1;j["state"]="dropped";j["final"]=t;j["drop_station"]=station
            emit(t,jid,station,"dropped")
    while heap and heap[0][0]<=horizon:
        t,_,_,kind,jid,station,from_time=heappop(heap);processed+=1
        if processed>2_000_000:raise ValueError("limite de eventos virtuais excedido")
        j=jobs[jid]
        if kind=="arrival":enter(jid,station,t)
        elif kind=="transfer":
            if j["state"]!="in_transit":raise AssertionError("transferência incoerente")
            j["transit"]+=t-from_time;enter(jid,station,t)
        else:
            r=rs[station];r.touch(t)
            if jid not in r.active or j["state"]!="in_service":raise AssertionError("conclusão sem serviço")
            begin=r.active.pop(jid);j["service"]+=t-begin;r.finished+=1
            j["index"]+=1
            if j["index"]==len(j["route"]):
                j["state"]="completed";j["final"]=t
                emit(t,jid,station,"completed")
            else:
                dest=j["route"][j["index"]];j["state"]="in_transit";until=t+lay.transit(station,dest);push(until,1,"transfer",jid,dest,t)
                emit(t,jid,station,"in_transit",destination=dest,until=until)
            if r.queue:
                next_id,entry=r.queue.popleft();start(next_id,station,entry,t)
        record=[t,kind,jid,station,j["state"]];trace.update(json.dumps(record,separators=(",",":")).encode()+b"\n")
        if len(observations)<200:observations.append({"t":t,"evento":kind,"job":jid,"estacao":station,"estado":j["state"]})
    names=("completed","dropped","queued","in_service","in_transit","scheduled")
    counts={k:sum(j["state"]==k for j in jobs.values()) for k in names}
    invariant_jobs=sum(counts.values())==len(arr) and counts["scheduled"]==0
    station_rows=[];invariants_station=True
    for k,r in sorted(rs.items()):
        r.touch(horizon)
        eq=r.arrived==r.started+len(r.queue)+r.dropped and r.started==r.finished+len(r.active)
        cap=r.busy_area<=r.capacity*horizon+1e-7 and r.queue_area<=r.limit*horizon+1e-7 and len(r.active)<=r.capacity and len(r.queue)<=r.limit and min(r.busy_area,r.queue_area)>=-1e-8
        invariants_station&=eq and cap
        station_rows.append({"id":k,"capacity":r.capacity,"queue_limit":r.limit,"arrived":r.arrived,"started":r.started,"completed_visits":r.finished,"dropped":r.dropped,"queued":len(r.queue),"in_service":len(r.active),"max_queue":r.max_queue,"avg_queue":r.queue_area/horizon,"busy_time":r.busy_area,"queue_time":r.queue_area,"utilization":r.busy_area/(r.capacity*horizon) if r.capacity else None,"wait_p50":quantile(r.waits,.5),"wait_p95":quantile(r.waits,.95),"conservation":eq,"time_bounded":cap})
    comp=[j for j in jobs.values() if j["state"]=="completed"]
    time_ok=all(math.isclose(j["final"]-j["arrival"],j["wait"]+j["service"]+j["transit"],rel_tol=1e-9,abs_tol=1e-8) for j in comp)
    states_consistent=counts["queued"]==sum(len(r.queue) for r in rs.values()) and counts["in_service"]==sum(len(r.active) for r in rs.values()) and counts["dropped"]==sum(r.dropped for r in rs.values())
    waits=[j["wait"] for j in comp];sojourn=[j["final"]-j["arrival"] for j in comp]
    pressure=sorted(station_rows,key=lambda r:(-(r["dropped"]+r["queued"]),-r["max_queue"],-(r["utilization"] if r["utilization"] is not None else 0),r["id"]))
    result={"schema":"fconstrutor.simulation/1","layout":lay.name,"seed":seed,"horizon":horizon,"arrivals":len(arr),"states":counts,"throughput_per_virtual_min":counts["completed"]/horizon,"wait_p50":quantile(waits,.5),"wait_p95":quantile(waits,.95),"completed_mean_sojourn":fmean(sojourn) if sojourn else None,"stations":station_rows,"pressure_candidates":[{"id":r["id"],"queued":r["queued"],"dropped":r["dropped"],"max_queue":r["max_queue"],"utilization":r["utilization"]} for r in pressure],"virtual_path_distance":lay.total_distance(),"virtual_cost":lay.cost(),"events_processed":processed,"event_digest":trace.hexdigest(),"event_sample":observations,"layout_digest":digest(lay.to_dict()),"arrivals_digest":digest([{"time":a.time,"job_type":a.job_type} for a in arr]),"invariants":{"jobs":invariant_jobs,"stations":invariants_station,"completed_time":time_ok,"states_consistent":states_consistent},"scope":"somente modelo virtual; não valida planta física, energia, segurança nem operação real"}
    if not all(result["invariants"].values()):raise AssertionError("invariante violado")
    return result
def demand(layout,horizon=60,count=30,seed=42,kind="uniforme",interval=1.5,job_type=None):
    lay=validate_layout(layout);horizon=number(horizon,"horizonte",1e-6);count=integer(count,"quantidade",0,10000);seed=integer(seed,"seed",0,2**32-1);interval=number(interval,"intervalo",1e-6)
    jt=job_type or next(iter(lay.routes))
    if jt not in lay.routes:raise ValueError("tipo de job desconhecido")
    if kind not in ("uniforme","variavel","poisson"):raise ValueError("demanda desconhecida")
    r=Random(seed);t=0;out=[]
    for i in range(count):
        if i:
            if kind=="uniforme":t+=interval
            elif kind=="variavel":t+=interval*r.uniform(.35,1.65)
            else:t+=r.expovariate(1/interval)
        if t>horizon:break
        out.append({"time":t,"job_type":jt})
    return out
def analytical_dd1(arrival_times,service_time,horizon):
    """Referência independente D/D/1 sem limite de fila; tempos ordenados."""
    s=number(service_time,"serviço",1e-6);h=number(horizon,"horizonte",1e-6);finish=0;waits=[];completed=0;busy=0;last=-1
    for t in arrival_times:
        t=number(t,"chegada",0,h)
        if t<last:raise ValueError("chegadas não ordenadas")
        begin=max(t,finish);finish=begin+s;last=t
        if finish<=h:completed+=1;waits.append(begin-t)
        busy+=max(0,min(h,finish)-begin)
    return {"completed":completed,"wait_p50":quantile(waits,.5),"wait_p95":quantile(waits,.95),"utilization":busy/h,"assumption":"D/D/1 com fila ilimitada e serviço fixo"}
def compare_layouts(layouts,seeds,arrival_factory,horizon=60):
    """Mesmos seeds e mesmas chegadas por seed. Nenhuma recomendação sem 50 provas."""
    if not isinstance(layouts,list) or not 2<=len(layouts)<=8:raise ValueError("2–8 layouts")
    if not isinstance(seeds,list) or not 1<=len(seeds)<=200 or len(set(seeds))!=len(seeds):raise ValueError("sementes únicas 1–200")
    lays=[validate_layout(x) for x in layouts]
    if len(set(l.name for l in lays))!=len(lays) or any(l.routes!=lays[0].routes for l in lays):raise ValueError("nomes únicos e mesmas rotas para comparação")
    rows=[];all_results=[]
    # Arrivals geradas UMA VEZ por seed, compartilhadas entre alternativas.
    for seed in seeds:
        integer(seed,"seed",0,2**32-1);arr=arrival_factory(seed);all_results.append([simulate(l,arr,seed,horizon) for l in lays])
    for i,l in enumerate(lays):
        rr=[a[i] for a in all_results];tp=[x["throughput_per_virtual_min"] for x in rr];waits=[x["wait_p95"] for x in rr]
        row={"name":l.name,"seeds":len(rr),"mean_throughput":fmean(tp),"throughput_std":stdev(tp) if len(tp)>1 else 0,"mean_p95_wait":fmean(waits) if all(v is not None for v in waits) else None,"mean_drops":fmean(x["states"]["dropped"] for x in rr),"cost_virtual":l.cost(),"mean_completed":fmean(x["states"]["completed"] for x in rr),"results":[{"seed":x["seed"],"event_digest":x["event_digest"],"arrivals_digest":x["arrivals_digest"],"states":x["states"],"invariants":x["invariants"]} for x in rr]}
        rows.append(row)
    pairs=[]
    for i,l in enumerate(lays[1:],1):
        comp=[group[i]["states"]["completed"]-group[0]["states"]["completed"] for group in all_results]
        drops=[group[i]["states"]["dropped"]-group[0]["states"]["dropped"] for group in all_results]
        waits=[group[i]["wait_p95"]-group[0]["wait_p95"] if group[i]["wait_p95"] is not None and group[0]["wait_p95"] is not None else None for group in all_results]
        valid_waits=[v for v in waits if v is not None]
        pairs.append({"base":lays[0].name,"alternative":l.name,"seeds":len(seeds),"mean_completed_delta":fmean(comp),"min_completed_delta":min(comp),"max_completed_delta":max(comp),"completed_wins":sum(v>0 for v in comp),"completed_ties":sum(v==0 for v in comp),"completed_losses":sum(v<0 for v in comp),"mean_dropped_delta":fmean(drops),"mean_p95_wait_delta":fmean(valid_waits) if len(valid_waits)==len(seeds) else None,"paired_wait_coverage":len(valid_waits),"scope":"descrição emparelhada das sementes simuladas, não inferência física nem preço de equipamento"})
    enough=len(seeds)>=50 and all(r["mean_p95_wait"] is not None for r in rows)
    frontier=[]
    if enough:
        def dominates(a,b):
            x=(-a["mean_throughput"],a["mean_p95_wait"],a["cost_virtual"]);y=(-b["mean_throughput"],b["mean_p95_wait"],b["cost_virtual"])
            return all(i<=j for i,j in zip(x,y)) and any(i<j for i,j in zip(x,y))
        frontier=[a["name"] for a in rows if not any(dominates(b,a) for b in rows if b is not a)]
    return {"schema":"fconstrutor.comparison/1","validation_backend":validation_backend(),"paired_deltas":pairs,"same_seed":True,"same_arrivals_per_seed":all(len({r["arrivals_digest"] for r in group})==1 for group in all_results),"seeds":seeds,"rows":rows,"pareto_candidates":frontier,"comparison_eligible":enough,"reason":"candidatos virtuais não dominados, não escolha física" if enough else "menos de 50 sementes ou faltam jobs concluídos; sem recomendação","scope":"comparação estatística do modelo virtual"}
