"""Virtual presentation tape; one state-transition stream from the original DES."""
from bisect import bisect_right
from copy import deepcopy
from math import cos,sin,radians,isfinite
from .model import validate_layout, digest, number
from .simulation import validate_arrivals
STATES=('scheduled','queued','in_service','in_transit','completed','dropped')
MAX_ACTIONS=50000
class Tape:
    def __init__(self,limit=MAX_ACTIONS):
        if type(limit)is not int or not 1<=limit<=MAX_ACTIONS:raise ValueError('limite de replay')
        self.limit=limit;self.actions=[];self.overflow=False
    def __call__(self,event):
        if len(self.actions)>=self.limit:self.overflow=True;return
        self.actions.append(deepcopy(event))
    def seal(self,layout,arrivals,result):
        if self.overflow:return None
        return Replay(layout,arrivals,result,self.actions)
class Replay:
    def __init__(self,layout,arrivals,result,actions):
        self.layout=validate_layout(layout);self.horizon=number(result['horizon'],'horizonte',1e-6)
        arrivals=[{'time':a.time,'job_type':a.job_type} for a in validate_arrivals(arrivals,self.layout,self.horizon)]
        if result['layout_digest']!=digest(self.layout.to_dict()) or result['arrivals_digest']!=digest(arrivals):raise ValueError('replay: identidade DES')
        self.arrivals=deepcopy(arrivals);self.actions=deepcopy(actions);self.times=[]
        if len(self.actions)>MAX_ACTIONS:raise ValueError('replay: orçamento')
        self.initial={i:{'job':i,'type':a['job_type'],'state':'scheduled','station':None,'at':a['time'],'index':0} for i,a in enumerate(arrivals)}
        state=deepcopy(self.initial);last=-1
        for i,e in enumerate(self.actions):
            t=number(e['t'],'tempo',0,self.horizon)
            if t<last:raise ValueError('replay fora de ordem')
            last=t;self.times.append(t);self._apply(state,e,i)
        counts={k:sum(x['state']==k for x in state.values()) for k in result['states']}
        if counts!=result['states']:raise ValueError('replay não conserva itens')
        for r in result['stations']:
            for k in ('queued','in_service'):
                if sum(x['state']==k and x['station']==r['id'] for x in state.values())!=r[k]:raise ValueError('replay diverge de estação')
        self.final_counts=counts;self.event_digest=result['event_digest'];self.digest=digest({'layout':result['layout_digest'],'arrivals':result['arrivals_digest'],'DES':self.event_digest,'actions':self.actions})
        self._state=deepcopy(self.initial);self._index=0
    def _apply(self,states,e,seq):
        j=e.get('job');s=e.get('state');station=e.get('station')
        if j not in states or s not in STATES or station not in self.layout.station_by_id:raise ValueError('replay identidade inválida')
        prev=states[j];route=self.layout.routes[prev['type']];idx=e.get('index')
        if type(idx)is not int or not 0<=idx<=len(route):raise ValueError('replay índice')
        allowed={'scheduled':{'queued','in_service','dropped'},'queued':{'in_service'},'in_service':{'in_transit','completed'},'in_transit':{'queued','in_service','dropped'}}
        if s not in allowed.get(prev['state'],set()):raise ValueError('replay transição inválida')
        if s=='in_transit':
            if not 0<idx<len(route) or station!=route[idx-1] or e.get('destination')!=route[idx] or e['until']<e['t']:raise ValueError('trânsito inválido')
        elif s=='completed':
            if idx!=len(route) or station!=route[-1]:raise ValueError('conclusão inválida')
        elif idx>=len(route) or station!=route[idx]:raise ValueError('estação fora da rota')
        if s=='in_service' and e.get('until',-1)<e['t']:raise ValueError('serviço inválido')
        states[j]={**e,'type':prev['type'],'seq':seq}
        q=self.layout.station_by_id[station]
        if sum(x['state']=='queued' and x['station']==station for x in states.values())>q.queue_limit or sum(x['state']=='in_service' and x['station']==station for x in states.values())>q.capacity:raise ValueError('replay capacidade')
    def seek(self,t):
        t=number(t,'instante',0,self.horizon);n=bisect_right(self.times,t)
        if n<self._index:self._state=deepcopy(self.initial);self._index=0
        while self._index<n:self._apply(self._state,self.actions[self._index],self._index);self._index+=1
        jobs=deepcopy(self._state)
        counts={k:sum(x['state']==k for x in jobs.values()) for k in STATES}
        stations={s.id:{'queue':[j for j,x in sorted(jobs.items(),key=lambda z:z[1].get('seq',-1)) if x['state']=='queued' and x['station']==s.id],'active':[j for j,x in sorted(jobs.items(),key=lambda z:z[1].get('seq',-1)) if x['state']=='in_service' and x['station']==s.id]} for s in self.layout.stations}
        return {'time':t,'event_index':n,'jobs':jobs,'counts':counts,'stations':stations,'recent':deepcopy(self.actions[max(0,n-10):n]),'replay_sha':self.digest}
def item_position(layout,job,t,slot=0):
    s=job['state']; by=layout.station_by_id
    if s=='in_transit':
        a,b=by[job['station']],by[job['destination']];dt=job['until']-job['t'];f=1 if dt<=0 else max(0,min(1,(t-job['t'])/dt))
        return ((a.x+a.width/2)*(1-f)+(b.x+b.width/2)*f,(a.y+a.height/2)*(1-f)+(b.y+b.height/2)*f,.28)
    if s in ('queued','in_service'):
        a=by[job['station']]
        if s=='queued':return (a.x+.12+min(7,slot)*a.width/8,max(.08,a.y-.24),.12)
        return (a.x+.22+min(7,slot)*a.width/8,a.y+a.height/2,.95)
    return None
class Camera:
    def __init__(self,yaw=35,elevation=38,zoom=1):
        self.yaw=float(yaw)%360;self.elevation=max(15,min(85,float(elevation)));self.zoom=max(.6,min(2.5,float(zoom)))
    def rotate(self,dyaw,delev=0):return Camera(self.yaw+dyaw,self.elevation+delev,self.zoom)
    def project(self,point,center,scale,viewport):
        x,y,z=point;x-=center[0];y-=center[1];a=radians(self.yaw);e=radians(self.elevation)
        u=x*cos(a)-y*sin(a);v=x*sin(a)+y*cos(a)
        vertical=v*sin(e)-z*cos(e);depth=v*cos(e)+z*sin(e)
        return (viewport[0]/2+u*scale*self.zoom,viewport[1]/2+vertical*scale*self.zoom,depth)

