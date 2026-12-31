"""Scene geometry in virtual coordinates; no physical engineering or device commands."""
from math import hypot,isfinite
import json
from pathlib import Path
from .model import Layout,validate_layout,digest
from .replay import item_position
FACES=((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
def prism(entity,kind,corners,z0,z1,col,**meta):
    v=[(float(x),float(y),float(z)) for z in (z0,z1) for x,y in corners]
    return {'id':entity,'kind':kind,'vertices':v,'faces':FACES,'color':col,'meta':meta}
def box(entity,kind,x,y,z,w,h,d,col,**meta):
    return prism(entity,kind,((x,y),(x+w,y),(x+w,y+h),(x,y+h)),z,z+d,col,**meta)
def belt(entity,a,b,width,kind):
    x,y=a;X,Y=b;dist=hypot(X-x,Y-y)
    if dist<=1e-9:return None
    ux=-(Y-y)*width/(2*dist);uy=(X-x)*width/(2*dist)
    return prism(entity,'belt',((x+ux,y+uy),(X+ux,Y+uy),(X-ux,Y-uy),(x-ux,y-uy)),.04,.2,'#496d78',edge_kind=kind)
def build_scene(layout,frame=None):
    lay=layout if isinstance(layout,Layout) else validate_layout(layout);mesh=[box('floor','floor',0,0,-.07,lay.width,lay.height,.07,'#16323c')]
    by=lay.station_by_id
    for i,e in enumerate(lay.edges):
        a,b=by[e.source],by[e.target]
        q=belt('belt:'+str(i),(a.x+a.width/2,a.y+a.height/2),(b.x+b.width/2,b.y+b.height/2),.09 if e.kind=='sem_esteira' else .28 if e.kind=='mini_esteira_virtual' else .43,e.kind)
        if q and e.kind=='sem_esteira':q['kind']='flow_reference';q['color']='#40606b'
        if q:
            mesh.append(q)
            # Decorative virtual conveyor guides: actual XYZ geometry, never physical dimensions.
            if e.kind!='sem_esteira' and len(lay.edges)<=48:
                start=(a.x+a.width/2,a.y+a.height/2);end=(b.x+b.width/2,b.y+b.height/2)
                dx=end[0]-start[0];dy=end[1]-start[1];dist=hypot(dx,dy)
                if dist>1e-9:
                    ux,uy=dx/dist,dy/dist;vx,vy=-uy,ux
                    width=.28 if e.kind=='mini_esteira_virtual' else .43
                    n=max(2,min(8,int(dist/.5)))
                    for k in range(1,n):
                        t=k/n;cx=start[0]+dx*t;cy=start[1]+dy*t
                        corners=[(cx+ux*u+vx*v,cy+uy*u+vy*v) for u,v in ((-.035,-width/2),(.035,-width/2),(.035,width/2),(-.035,width/2))]
                        mesh.append(prism(f'belt:{i}:guide:{k}','guide',corners,.2,.225,'#83a3ab',edge=i,visual_only=True))
    for s in lay.stations:
        state=frame['stations'][s.id] if frame else {'active':[],'queue':[]}
        mesh.append(box('station:'+s.id,'station',s.x,s.y,0,s.width,s.height,.85,'#2e7f84' if s.capacity else '#78404e',station=s.id,capacity=s.capacity,queue_limit=s.queue_limit,active_ids=state['active'],queue_ids=state['queue']))
    for ident,point in (('entrada',lay.entrada),('saida',lay.saida)):
        mesh.append(box(ident,'marker',max(0,point[0]-.1),max(0,point[1]-.1),0,.22,.22,.22,'#d69e56'))
    if frame:
        for j,job in frame['jobs'].items():
            state=job['state'];slot=0
            if state in ('queued','in_service'):
                ids=frame['stations'][job['station']]['queue' if state=='queued' else 'active'];slot=ids.index(j)
                if slot>=8:continue # IDs preserved in station metadata and selection list; avoid visual congestion.
            q=item_position(lay,job,frame['time'],slot)
            if q:
                size=.12 if state=='queued' else .18
                x,y,z=q;mesh.append(box('job:'+str(j),'job',x-size/2,y-size/2,z,size,size,size,'#ffbd65' if state=='queued' else '#91efbd' if state=='in_service' else '#80cbff',job=j,state=state,station=job['station'],destination=job.get('destination'),virtual_position=q))
    ids=[x['id'] for x in mesh];assert len(ids)==len(set(ids))
    return {'schema':'oficina-fabricas.scene3d/1','units':'m_virtuais','layout_digest':digest(lay.to_dict()),'time':frame['time'] if frame else None,'replay_sha':frame['replay_sha'] if frame else None,'meshes':mesh,'counts':frame['counts'] if frame else None,'visible_job_count':sum(x['kind']=='job' for x in mesh),'scope':'visualization_virtual_only_no_hardware'}
def obj_text(scene):
    if scene.get('schema')!='oficina-fabricas.scene3d/1':raise ValueError('scene schema')
    out=['# OFICINA DE FABRICAS P06 - virtual scene, no physical dimensions','# time='+str(scene['time'])+' replay_sha='+str(scene['replay_sha'])]
    offset=1;ids=set()
    for m in scene['meshes']:
        ident=m['id']
        if ident in ids or not isinstance(ident,str) or any(c.isspace() for c in ident):raise ValueError('invalid mesh id')
        ids.add(ident);out.append('o '+ident)
        for vertex in m['vertices']:
            if len(vertex)!=3 or not all(isfinite(float(a)) for a in vertex):raise ValueError('vertex')
            out.append('v '+' '.join(format(float(a),'.9g') for a in vertex))
        for face in m['faces']:
            if len(face)<3 or any(type(i)is not int or not 0<=i<len(m['vertices']) for i in face):raise ValueError('face')
            out.append('f '+' '.join(str(offset+i) for i in face))
        offset+=len(m['vertices'])
    return '\n'.join(out)+'\n'
def export_scene(scene,path):
    p=Path(path);companion=p.with_suffix('.scene.json')
    if p.suffix.lower()!='.obj' or p.exists() or companion.exists():raise ValueError('escolha novo OBJ; não sobrescrever arquivos')
    data=obj_text(scene);body=json.dumps(scene,ensure_ascii=False,allow_nan=False,indent=2)
    created=False
    try:
        with p.open('x',encoding='utf8') as stream:stream.write(data)
        created=True
        with companion.open('x',encoding='utf8') as stream:stream.write(body)
    except Exception:
        # Roll back only our exact complete file; never remove an unexpected or preexisting target.
        if created and p.is_file() and p.read_text(encoding='utf8')==data:p.unlink()
        raise
    return {'obj':str(p),'scene':str(companion),'scene_sha':digest(scene)}

