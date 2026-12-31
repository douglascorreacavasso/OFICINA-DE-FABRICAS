"""Dados sintéticos, não correspondem a máquinas ou limites físicos."""
from copy import deepcopy
def demo_layout():
    def station(id,x,y,service,capacity=1,queue=8):
        return {"id":id,"capacity":capacity,"service_distribution":{"kind":"fixed","value":service},"queue_limit":queue,"x":x,"y":y,"width":1.6,"height":1.35,"cost_units":float(capacity*5)}
    ss=[station("classificar",1,1,1.5),station("processar",4,1,3),station("verificar",4,4,1.2),station("embalar",1,4,1)]
    return {"schema":"fconstrutor.layout/1","name":"Bancada civil virtual","units":"m_virtuais","room":{"width":10,"height":7},"entrada":[0,1],"saida":[0,6],"stations":ss,"edges":[{"source":a["id"],"target":b["id"],"kind":"esteira_virtual","delay":.1,"cost_units":1} for a,b in zip(ss,ss[1:])],"routes":{"lote_civil":[x["id"] for x in ss]},"distance_cost_factor":.2,"delay_per_m_virtual":.05}
def scenario(name,layout=None):
    d=deepcopy(layout or demo_layout())
    if name=="gargalo":
        d["stations"][1]["service_distribution"]={"kind":"fixed","value":6};d["name"]="Gargalo virtual"
    elif name=="indisponivel":
        d["stations"][1]["capacity"]=0;d["name"]="Recurso indisponível"
    elif name=="variavel":
        d["stations"][1]["service_distribution"]={"kind":"uniform","min":1,"max":5};d["name"]="Demanda e serviço variáveis"
    elif name=="capacidade":
        d["stations"][1]["capacity"]=2;d["stations"][1]["cost_units"]+=5;d["name"]="Alternativa de capacidade virtual"
    elif name!="base":raise ValueError("cenário desconhecido")
    return d
def single_station(capacity=1,queue=100,service_time=2):
    return {"schema":"fconstrutor.layout/1","name":"Controle D/D/1","units":"m_virtuais","room":{"width":4,"height":4},"entrada":[0,0],"saida":[4,4],"stations":[{"id":"s","capacity":capacity,"service_distribution":{"kind":"fixed","value":service_time},"queue_limit":queue,"x":1,"y":1,"width":1,"height":1,"cost_units":capacity}],"edges":[],"routes":{"job":["s"]}}
