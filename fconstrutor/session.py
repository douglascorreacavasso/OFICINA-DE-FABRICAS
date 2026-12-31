"""Persistencia de replay virtual completo, sem retomar hardware ou executar arquivos."""
import json, math
from pathlib import Path
from .model import validate_layout, digest, number, integer, keys
from .simulation import simulate, validate_arrivals, demand
from .replay import Tape, Camera
from .scene3d import build_scene
SCHEMA="oficina-fabricas.replay-session/1"
MAX_BYTES=2_000_000

def mixed_demand(layout,horizon,count,seed,kind,interval):
    lay=validate_layout(layout)
    rows=demand(lay,horizon,count,seed,kind,interval)
    types=list(lay.routes)
    return [dict(a,job_type=types[i%len(types)]) for i,a in enumerate(rows)]

def _camera(c):
    keys(c,("yaw","elevation","zoom"))
    yaw=number(c["yaw"],"yaw",0,360);el=number(c["elevation"],"elevacao",15,85);z=number(c["zoom"],"zoom",.6,2.5)
    if yaw==360:raise ValueError("yaw fora do intervalo canonico")
    return Camera(yaw,el,z)
def _selection(s,frame,lay):
    if s is None:return None
    if not isinstance(s,str):raise ValueError("selecao invalida")
    if s not in {"station:"+i for i in lay.station_by_id}|{"job:"+str(j) for j in frame["jobs"]}:raise ValueError("selecao ausente")
    return s
def _decode_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("chave duplicada")
        d[k]=v
    return d
def _constant(_):raise ValueError("numero nao finito")
def _rebuild(layout,arrivals,seed,horizon):
    lay=validate_layout(layout);h=number(horizon,"horizonte",1e-6);s=integer(seed,"seed",0,2**32-1)
    a=[{"time":x.time,"job_type":x.job_type} for x in validate_arrivals(arrivals,lay,h)]
    if len(a)>2000:raise ValueError("limite de sessao replay")
    tape=Tape();result=simulate(lay,a,s,h,trace_sink=tape);replay=tape.seal(lay,a,result)
    if replay is None:raise ValueError("fita excede limite de replay")
    return result,replay
def _body(replay,result,time,camera,selected):
    frame=replay.seek(time);scene=build_scene(replay.layout,frame)
    return {"schema":SCHEMA,"layout":replay.layout.to_dict(),"arrivals":replay.arrivals,"seed":result["seed"],"horizon":replay.horizon,
            "time":frame["time"],"camera":camera,"selected":_selection(selected,frame,replay.layout),
            "proof":{"result":digest(result),"tape":replay.digest,"frame":digest(frame),"scene":digest(scene),"event":result["event_digest"],"event_index":frame["event_index"],"states":frame["counts"]}}
def create_session(replay,result,time,camera,selected=None):
    camera=vars(_camera(camera))
    # Independently reconstruct the original DES, not merely hash mutable UI objects.
    r,q=_rebuild(replay.layout,replay.arrivals,result["seed"],replay.horizon)
    if digest(r)!=digest(result) or q.digest!=replay.digest:raise ValueError("resultado/fita divergente")
    b=_body(q,r,time,camera,selected)
    return dict(b,checksum=digest(b))
def restore_session(record):
    keys(record,("schema","layout","arrivals","seed","horizon","time","camera","selected","proof","checksum"))
    if record["schema"]!=SCHEMA:raise ValueError("versao de sessao desconhecida")
    body={k:v for k,v in record.items() if k!="checksum"}
    if digest(body)!=record["checksum"]:raise ValueError("checksum divergente")
    c=_camera(record["camera"]);r,q=_rebuild(record["layout"],record["arrivals"],record["seed"],record["horizon"])
    expected=_body(q,r,record["time"],vars(c),record["selected"])
    if digest(expected)!=digest(body):raise ValueError("sessao nao reproduzida pelo DES")
    return r,q,expected["time"],c,expected["selected"]
def save_session(record,path):
    restore_session(record)
    p=Path(path);data=json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2)
    if len(data.encode('utf8'))>MAX_BYTES:raise ValueError("sessao excede limite")
    # Exclusive creation; never overwrite existing project or user files.
    with p.open("x",encoding="utf8",newline="\n") as f:f.write(data)
    return record["checksum"]
def load_session(path):
    p=Path(path)
    with p.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("sessao excede limite")
    return restore_session(json.loads(raw.decode("utf8"),object_pairs_hook=_decode_pairs,parse_constant=_constant))
