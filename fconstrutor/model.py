"""Contratos, validação de layout e alternativas puramente virtuais."""
from dataclasses import dataclass,asdict
from collections import defaultdict
import math,re,json,hashlib
try:
    from .vendor import argos_geometry,sentinela_esteiras
except ModuleNotFoundError as exc:
    if exc.name not in ("fconstrutor.vendor","fconstrutor.vendor.argos_geometry","fconstrutor.vendor.sentinela_esteiras"):raise
    argos_geometry=sentinela_esteiras=None
def validation_backend():
    return "vendor+local" if argos_geometry is not None and sentinela_esteiras is not None else "local_aabb_dag"
def local_aabb(stations,tol=1e-9):
    for i,a in enumerate(stations):
        for b in stations[i+1:]:
            if min(a.x+a.width,b.x+b.width)-max(a.x,b.x)>tol and min(a.y+a.height,b.y+b.height)-max(a.y,b.y)>tol:
                raise ValueError("AABB local: estações sobrepostas "+a.id+" / "+b.id)
def local_dag(ids,pairs):
    graph={k:[] for k in ids};degree={k:0 for k in ids}
    for a,b in pairs:graph[a].append(b);degree[b]+=1
    ready=[k for k in ids if degree[k]==0];visited=0
    while ready:
        a=ready.pop();visited+=1
        for b in graph[a]:
            degree[b]-=1
            if degree[b]==0:ready.append(b)
    if visited!=len(ids):raise ValueError("DAG local: ciclo detectado")

ID=re.compile(r"[A-Za-z0-9_-]{1,64}")
def number(x,field,lo=0,hi=1e6):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(f"{field}: número finito entre {lo} e {hi}")
    return float(x)
def integer(x,field,lo=0,hi=10000):
    if type(x) is not int or not lo<=x<=hi:raise ValueError(f"{field}: inteiro de {lo} a {hi}")
    return x
def ident(x,field):
    if not isinstance(x,str) or not ID.fullmatch(x):raise ValueError(f"{field}: identificador inválido")
    return x
def keys(x,required,optional=()):
    if not isinstance(x,dict) or not set(required)<=set(x)<=set(required)|set(optional):raise ValueError("Campos obrigatórios/permitidos: "+",".join(required))
def service(d):
    if not isinstance(d,dict):raise ValueError("distribuição inválida")
    k=d.get("kind")
    if k=="fixed":
        keys(d,("kind","value"));return {"kind":k,"value":number(d["value"],"serviço",1e-6)}
    if k=="uniform":
        keys(d,("kind","min","max"));a=number(d["min"],"mínimo serviço",1e-6);b=number(d["max"],"máximo serviço",a);return {"kind":k,"min":a,"max":b}
    if k=="exponential":
        keys(d,("kind","mean"));return {"kind":k,"mean":number(d["mean"],"média serviço",1e-6)}
    raise ValueError("distribuição: fixed, uniform ou exponential")
@dataclass(frozen=True)
class Station:
    id:str;capacity:int;service_distribution:dict;queue_limit:int;x:float;y:float;width:float;height:float;cost_units:float
    @classmethod
    def from_dict(cls,d):
        keys(d,("id","capacity","service_distribution","queue_limit","x","y","width","height"),("cost_units",))
        return cls(ident(d["id"],"estação"),integer(d["capacity"],"capacidade",0,64),service(d["service_distribution"]),integer(d["queue_limit"],"limite fila",0,10000),number(d["x"],"x"),number(d["y"],"y"),number(d["width"],"largura",1e-6),number(d["height"],"altura",1e-6),number(d.get("cost_units",0),"custo virtual"))
@dataclass(frozen=True)
class Edge:
    source:str;target:str;delay:float;kind:str;cost_units:float
    @classmethod
    def from_dict(cls,d):
        keys(d,("source","target","delay"),("kind","cost_units"))
        k=d.get("kind","sem_esteira")
        if k not in ("sem_esteira","esteira_virtual","mini_esteira_virtual","transferencia_virtual"):raise ValueError("tipo de fluxo virtual desconhecido")
        return cls(ident(d["source"],"origem"),ident(d["target"],"destino"),number(d["delay"],"demora virtual"),k,number(d.get("cost_units",0),"custo virtual"))
@dataclass(frozen=True)
class Arrival:
    time:float;job_type:str
    @classmethod
    def from_dict(cls,d):
        keys(d,("time","job_type"));return cls(number(d["time"],"chegada"),ident(d["job_type"],"tipo"))
@dataclass(frozen=True)
class Layout:
    name:str;units:str;width:float;height:float;entrada:tuple;saida:tuple;stations:tuple;edges:tuple;routes:dict;distance_cost_factor:float;delay_per_m_virtual:float
    def to_dict(self):
        return {"schema":"fconstrutor.layout/1","name":self.name,"units":self.units,"room":{"width":self.width,"height":self.height},"entrada":list(self.entrada),"saida":list(self.saida),"stations":[asdict(x) for x in self.stations],"edges":[asdict(x) for x in self.edges],"routes":{k:list(v) for k,v in self.routes.items()},"distance_cost_factor":self.distance_cost_factor,"delay_per_m_virtual":self.delay_per_m_virtual}
    @property
    def station_by_id(self):return {x.id:x for x in self.stations}
    @property
    def edge_by_pair(self):return {(x.source,x.target):x for x in self.edges}
    def length(self,src,dst):
        a,b=self.station_by_id[src],self.station_by_id[dst];return abs(a.x+a.width/2-b.x-b.width/2)+abs(a.y+a.height/2-b.y-b.height/2)
    def total_distance(self):
        stations=self.station_by_id
        distance=sum(self.length(e.source,e.target) for e in self.edges)
        # Métrica de layout inclui entrada/saída para cada rota declarada (uma vez por tipo).
        for route in self.routes.values():
            a,b=stations[route[0]],stations[route[-1]]
            distance+=abs(a.x+a.width/2-self.entrada[0])+abs(a.y+a.height/2-self.entrada[1])+abs(b.x+b.width/2-self.saida[0])+abs(b.y+b.height/2-self.saida[1])
        return distance
    def cost(self):return sum(x.cost_units for x in self.stations)+sum(x.cost_units for x in self.edges)+self.distance_cost_factor*self.total_distance()
    def transit(self,src,dst):return self.edge_by_pair[(src,dst)].delay+self.delay_per_m_virtual*self.length(src,dst)
def _point(x,w,h,n):
    if not isinstance(x,list) or len(x)!=2:raise ValueError(n+": informe [x,y]")
    return (number(x[0],n+" x",0,w),number(x[1],n+" y",0,h))
def validate_layout(d):
    if isinstance(d,Layout):d=d.to_dict()
    keys(d,("schema","name","units","room","entrada","saida","stations","edges","routes"),("distance_cost_factor","delay_per_m_virtual"))
    if d["schema"]!="fconstrutor.layout/1" or d["units"]!="m_virtuais" or not isinstance(d["name"],str) or not d["name"].strip() or len(d["name"])>120:raise ValueError("layout: versão, nome ou unidade virtual inválidos")
    keys(d["room"],("width","height"));w=number(d["room"]["width"],"largura",.1,1e4);h=number(d["room"]["height"],"altura",.1,1e4)
    ent=_point(d["entrada"],w,h,"entrada");out=_point(d["saida"],w,h,"saída")
    if not isinstance(d["stations"],list) or not 1<=len(d["stations"])<=64 or not isinstance(d["edges"],list) or len(d["edges"])>512 or not isinstance(d["routes"],dict) or not 1<=len(d["routes"])<=64:raise ValueError("estações, ligações ou rotas fora de limite")
    ss=tuple(Station.from_dict(x) for x in d["stations"]);by={x.id:x for x in ss}
    if len(by)!=len(ss):raise ValueError("estação repetida")
    if any(s.x+s.width>w+1e-9 or s.y+s.height>h+1e-9 for s in ss):raise ValueError("estação fora da área virtual")
    # ARGOS original: AABB 3D aplicado a caixas de plano com altura virtual 1.
    local_aabb(ss)
    if argos_geometry is not None:
        g=argos_geometry.inspect({"objects":[{"id":s.id,"min":[s.x,s.y,0],"max":[s.x+s.width,s.y+s.height,1]} for s in ss]},tolerance=1e-9)
        if g["findings"]:raise ValueError("ARGOS AABB: "+str(g["findings"]))
    ee=tuple(Edge.from_dict(x) for x in d["edges"]);pairs={(x.source,x.target) for x in ee}
    if len(pairs)!=len(ee) or any(a not in by or b not in by or a==b for a,b in pairs):raise ValueError("ligação repetida ou desconhecida")
    # SENTINELA original: portas tipadas, DAG; um trilho virtual, não executor.
    incoming=defaultdict(list)
    for i,e in enumerate(ee):incoming[e.target].append((i,e.source))
    plan={"nos":[{"id":s.id,"esteira":"virtual","motor":"estacao_declarada","versao":"1.0.0","entradas":{f"p{i}":"objeto" for i,_ in incoming[s.id]},"saidas":{"job":"objeto"},"recursos_exclusivos":[],"custo_ms":0,"memoria_mb":0,"juncao":"nenhuma"} for s in ss],"conexoes":[{"origem":e.source,"saida":"job","destino":e.target,"entrada":f"p{i}"} for i,e in enumerate(ee)],"externas":{},"limites":{"ms":0,"memoria_mb":0}}
    local_dag(by,pairs)
    if sentinela_esteiras is not None:
        guard=sentinela_esteiras.executar({"dados":{"plano":plan,"evidencias":[]}})
        if guard.get("plano_valido") is not True:raise ValueError("SENTINELA DAG/contrato: "+str(guard.get("erros_plano",guard.get("erro"))))
    routes={}
    for k,x in d["routes"].items():
        ident(k,"tipo de job")
        if not isinstance(x,list) or not 1<=len(x)<=len(ss) or not all(isinstance(y,str) and y in by for y in x) or len(set(x))!=len(x) or any((a,b) not in pairs for a,b in zip(x,x[1:])):raise ValueError("rota inválida: "+k)
        routes[k]=tuple(x)
    used={y for route in routes.values() for y in route}
    if used!=set(by):raise ValueError("estações sem rota: "+",".join(sorted(set(by)-used)))
    return Layout(d["name"].strip(),d["units"],w,h,ent,out,ss,ee,routes,number(d.get("distance_cost_factor",0),"custo distância",0,10000),number(d.get("delay_per_m_virtual",0),"demora distância",0,10000))
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()
def propose_layouts(layout,gap=.35):
    """Empacotamento virtual determinístico, não otimização global nem engenharia física."""
    lay=validate_layout(layout);gap=number(gap,"folga virtual",0.01,10);raw=lay.to_dict()
    used=[]
    def attempt(name,positions):
        d=lay.to_dict();d["name"]=name
        for q in d["stations"]:q["x"],q["y"]=positions[q["id"]]
        try:used.append({"name":name,"valido":True,"layout":validate_layout(d).to_dict()})
        except ValueError as e:used.append({"name":name,"valido":False,"motivo":str(e)})
    ss=list(lay.stations);x=gap;pos={}
    for s in ss:pos[s.id]=(x,gap);x+=s.width+gap
    attempt("Linha virtual",pos)
    n=(len(ss)+1)//2;first,second=ss[:n],ss[n:];x=gap;pos={}
    for s in first:pos[s.id]=(x,gap);x+=s.width+gap
    corner=first[-1];cx=pos[corner.id][0];y=gap+corner.height+gap
    for s in second:pos[s.id]=(cx,y);y+=s.height+gap
    attempt("L virtual",pos)
    x=gap;pos={}
    for s in first:pos[s.id]=(x,gap);x+=s.width+gap
    y=gap+max(s.height for s in first)+gap;x=lay.width-gap
    for s in second:x-=s.width;pos[s.id]=(x,y);x-=gap
    attempt("U virtual",pos)
    return used

def capacity_alternative(layout,station_id):
    """Single-factor virtual intervention: one extra server; no actual equipment."""
    lay=validate_layout(layout);ident(station_id,"estação")
    if station_id not in lay.station_by_id:raise ValueError("estação desconhecida")
    d=lay.to_dict();d["name"]=(lay.name[:70]+" | +1 "+station_id)[:120]
    for row in d["stations"]:
        if row["id"]==station_id:
            if row["capacity"]>=64:raise ValueError("capacidade já no máximo virtual")
            row["capacity"]+=1
    return validate_layout(d).to_dict()
