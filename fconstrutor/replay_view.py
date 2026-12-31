"""Mesa 3D: projected 3D meshes, same DES tape, local OBJ export."""
import tkinter as tk
from tkinter import ttk,filedialog
from math import hypot
from .model import validate_layout
from .replay import Camera
from .scene3d import build_scene,export_scene
from .session import create_session,save_session,load_session
BG='#101922';SURFACE='#172832';INK='#e3f5f4';ACCENT='#81eecc';MUTED='#8faeb4';WARN='#ffd589'
class ReplayView:
    def __init__(self,parent,app):
        self.app=app;self.parent=parent;self.camera=Camera();self.replay=None;self.layout=None;self.frame=None;self.scene=None;self.selected=None;self.playing=False;self._draw_pending=False
        bar=ttk.Frame(parent);bar.pack(fill='x',pady=(0,6))
        for label,fn in [('Executar DES',lambda:app.run(False)),('▶ / pausa',self.toggle),('|◀',lambda:self.set_time(0)),('◀ evento',lambda:self.step(-1)),('evento ▶',lambda:self.step(1)),('Vista ISO',lambda:self.camera_set(35,38)),('Topo',lambda:self.camera_set(0,85)),('Orbitar ↺',lambda:self.orbit(-15)),('Orbitar ↻',lambda:self.orbit(15)),('OBJ + JSON',self.export)]:
            ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
        session_bar=ttk.Frame(parent);session_bar.pack(fill='x',pady=(0,3))
        ttk.Button(session_bar,text='Salvar sessao DES',command=self.save_replay).pack(side='left',padx=2)
        ttk.Button(session_bar,text='Retomar sessao DES',command=self.open_replay).pack(side='left',padx=2)
        self.time=tk.DoubleVar(value=0);row=ttk.Frame(parent);row.pack(fill='x')
        self.timeline=ttk.Scale(row,from_=0,to=1,variable=self.time,command=lambda _:self.schedule());self.timeline.pack(side='left',fill='x',expand=True,padx=8)
        self.time_text=tk.StringVar(value='Sem execução · planta virtual');ttk.Label(row,textvariable=self.time_text,width=36).pack(side='right')
        content=ttk.Frame(parent);content.pack(fill='both',expand=True,pady=6)
        self.canvas=tk.Canvas(content,bg='#101d27',highlightthickness=1,highlightbackground='#345668');self.canvas.pack(side='left',fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda e:self.schedule());self.canvas.bind('<Button-1>',self.pick);self.canvas.bind('<MouseWheel>',self.zoom)
        self.canvas.bind('<ButtonPress-3>',self.drag_start);self.canvas.bind('<B3-Motion>',self.drag)
        side=ttk.Frame(content,width=255);side.pack(side='right',fill='y',padx=(8,0));side.pack_propagate(False)
        self.summary=tk.StringVar(value='Aguardando DES');ttk.Label(side,textvariable=self.summary,wraplength=245,font=('Segoe UI',10,'bold')).pack(fill='x',pady=4)
        ttk.Label(side,text='Entidades / IDs').pack(anchor='w')
        self.items=tk.Listbox(side,bg=SURFACE,fg=INK,selectbackground='#2d5860',height=10,font=('Segoe UI',9));self.items.pack(fill='both',expand=True)
        self.items.bind('<<ListboxSelect>>',self.select_list)
        self.details=tk.StringVar(value='Clique em estação ou item.');ttk.Label(side,textvariable=self.details,wraplength=245).pack(fill='x',pady=6)
        ttk.Label(side,text='Últimos eventos reais').pack(anchor='w')
        self.events=tk.Listbox(side,bg=SURFACE,fg=INK,height=6,font=('Consolas',8));self.events.pack(fill='x')
        ttk.Label(parent,text='Geometria XYZ virtual · projeção orbital ortográfica · amarelo: fila · verde: serviço · azul: transferência · sem equipamento',wraplength=1000).pack(fill='x')
    def set_layout(self,layout):
        self.playing=False;self.replay=None;self.frame=None;self.selected=None
        try:self.layout=validate_layout(layout)
        except ValueError:self.layout=None
        self.timeline.configure(to=1);self.time.set(0);self.schedule()
    def set_replay(self,replay):
        self.playing=False
        if replay is None:self.replay=None;self.frame=None;self.schedule();return
        self.replay=replay;self.layout=replay.layout;self.timeline.configure(to=replay.horizon);self.time.set(0);self.selected=None;self.schedule()
    def schedule(self):
        if not self._draw_pending:
            self._draw_pending=True;self.parent.after_idle(self.draw)
    def set_time(self,t):
        if self.replay:self.time.set(max(0,min(self.replay.horizon,float(t))));self.schedule()
    def step(self,d):
        if not self.replay:return
        t=self.time.get()
        seq=[x for x in self.replay.times if x>t+1e-9] if d>0 else [x for x in self.replay.times if x<t-1e-9]
        self.set_time((min(seq) if d>0 else max(seq)) if seq else (self.replay.horizon if d>0 else 0))
    def toggle(self):
        if not self.replay:return
        self.playing=not self.playing
        if self.playing:
            if self.time.get()>=self.replay.horizon:self.time.set(0)
            self.tick()
    def tick(self):
        if not self.playing or not self.replay:return
        t=min(self.replay.horizon,self.time.get()+max(.02,self.replay.horizon/180))
        self.set_time(t)
        if t>=self.replay.horizon:self.playing=False;return
        self.parent.after(65,self.tick)
    def camera_set(self,yaw,elev):self.camera=Camera(yaw,elev,self.camera.zoom);self.schedule()
    def orbit(self,d):self.camera=self.camera.rotate(d);self.schedule()
    def zoom(self,e):self.camera=Camera(self.camera.yaw,self.camera.elevation,self.camera.zoom*(1.13 if e.delta>0 else 1/1.13));self.schedule()
    def drag_start(self,e):self._last=(e.x,e.y)
    def drag(self,e):
        dx=e.x-self._last[0];dy=e.y-self._last[1];self._last=(e.x,e.y);self.camera=self.camera.rotate(dx*.5,dy*.3);self.schedule()
    def pick(self,e):
        for i in reversed(self.canvas.find_overlapping(e.x-1,e.y-1,e.x+1,e.y+1)):
            tag=next((x[4:] for x in self.canvas.gettags(i) if x.startswith('ent:')),None)
            if tag and (tag.startswith('station:') or tag.startswith('job:')):self.selected=tag;self.draw();return
    def select_list(self,event=None):
        sel=self.items.curselection()
        if sel and sel[0]<len(self.ids):self.selected=self.ids[sel[0]];self.details.set(self.describe());self.schedule()
    def describe(self):
        if not self.selected:return 'Selecione estação ou item.'
        if self.selected.startswith('station:'):
            sid=self.selected.split(':',1)[1];s=self.layout.station_by_id.get(sid)
            r=self.frame['stations'].get(sid,{}) if self.frame else {}
            return f'{sid} · cap {s.capacity} · fila {s.queue_limit}\nEm serviço: {r.get("active",[])}\nFila FIFO: {r.get("queue",[])}' if s else 'Estação ausente'
        if self.frame and self.selected.startswith('job:'):
            j=int(self.selected.split(':')[1]);r=self.frame['jobs'].get(j)
            if r:return f'Item #{j} · {r["state"]}\nEstação: {r.get("station")} → {r.get("destination","—")}\nEvento: {r.get("t",r.get("at",0)):.3f} min v.'
        return 'Seleção sem evento.'
    def draw(self):
        self._draw_pending=False;c=self.canvas;c.delete('all')
        if self.layout is None:
            c.create_text(30,30,text='Layout inválido · corrija a mesa Mapa',anchor='nw',fill=WARN);return
        self.frame=self.replay.seek(self.time.get()) if self.replay else None
        self.scene=build_scene(self.layout,self.frame);w=max(100,c.winfo_width());h=max(100,c.winfo_height())
        d=hypot(self.layout.width,self.layout.height)+1.2;scale=min((w-18)/d,(h-18)/d)*1.22
        project=lambda v:self.camera.project(v,(self.layout.width/2,self.layout.height/2),scale,(w,h))
        c.create_rectangle(0,0,w,h,fill='#101d27',outline='')
        faces=[];labels=[];joblabels=[]
        for m in self.scene['meshes']:
            v=[project(q) for q in m['vertices']]
            for fi,f in enumerate(m['faces']):
                q=[v[i] for i in f];depth=sum(p[2] for p in q)/len(q)
                base=m['color'];factor=(.77,1.12,.9,.82,.94,.86)[fi]
                shade='#'+''.join(f'{max(0,min(255,round(int(base[k:k+2],16)*factor))):02x}' for k in (1,3,5))
                group=0 if m['kind']=='floor' else 2 if m['kind']=='job' else 1
                faces.append((group,depth,m['id'],shade,[a for p in q for a in p[:2]],m['kind']))
            if m['kind']=='job':
                top=v[4:];joblabels.append((sum(x[0] for x in top)/4,sum(x[1] for x in top)/4-8,m['id']))
            if m['kind'] in ('station','marker'):
                top=v[4:];labels.append((sum(x[0] for x in top)/4,sum(x[1] for x in top)/4-9,m['id']))
        grid_drawn=False
        for group,depth,ident,color,xy,kind in sorted(faces,key=lambda x:(x[0],x[1])):
            if group and not grid_drawn:
                grid_drawn=True
                for k in range(1,11):
                    x=self.layout.width*k/11;y=self.layout.height*k/11
                    for a,b in (((x,0,.005),(x,self.layout.height,.005)),((0,y,.005),(self.layout.width,y,.005))):
                        c.create_line(*project(a)[:2],*project(b)[:2],fill='#25414b',width=1)
            c.create_polygon(*xy,fill=color,outline=ACCENT if ident==self.selected else '#375766',width=2 if ident==self.selected else 1,tags=('ent:'+ident,))
        for x,y,ident in labels:
            label=ident.split(':',1)[-1]
            if self.frame and ident.startswith('station:'):
                s=self.frame['stations'][label];label+=f'  {len(s["active"])}|{len(s["queue"])}'
            c.create_text(x,y,text=label,fill=INK,font=('Segoe UI',9,'bold'),tags=('ent:'+ident,))
        for x,y,ident in joblabels:
            if ident!=self.selected:continue
            c.create_text(x,y,text='#'+ident.split(':')[1],fill='#ffe7ad' if ident==self.selected else '#c8faff',font=('Segoe UI',8,'bold'),tags=('ent:'+ident,))
        if self.frame:
            k=self.frame['counts'];c.create_text(14,14,anchor='nw',text=f'REPLAY {self.frame["time"]:.2f} min v. | fila {k["queued"]} · serviço {k["in_service"]} · trânsito {k["in_transit"]} · concluídos {k["completed"]}',fill=ACCENT,font=('Segoe UI',10,'bold'))
            c.create_text(14,h-12,anchor='sw',text='Marcadores de estado realçado sobre geometria 3D; não representam oclusão física.',fill=MUTED,font=('Segoe UI',8))
        self.ids=['station:'+s.id for s in self.layout.stations]
        if self.frame:
            self.ids+=['job:'+str(j) for j in sorted(self.frame['jobs'])]
            states=self.frame['counts'];self.summary.set(f'Concluídos {states["completed"]} · descartes {states["dropped"]}\nFila {states["queued"]} · serviço {states["in_service"]} · trânsito {states["in_transit"]}\n{self.scene["visible_job_count"]} marcadores visíveis')
            self.time_text.set(f'{self.frame["time"]:.2f} / {self.replay.horizon:.2f} min v. · ação {self.frame["event_index"]}')
        else:self.summary.set('Planta virtual · execute DES para replay');self.time_text.set('Sem execução sincronizada')
        self.items.delete(0,'end')
        for ident in self.ids:
            label=ident
            if self.frame and ident.startswith('job:'):label+=' · '+self.frame['jobs'][int(ident.split(':')[1])]['state']
            self.items.insert('end',label)
        if self.selected in self.ids:self.items.selection_set(self.ids.index(self.selected))
        self.details.set(self.describe());self.events.delete(0,'end')
        for e in (self.frame['recent'] if self.frame else []):self.events.insert('end',f'{e["t"]:6.2f} #{e["job"]} {e["state"]}')
    def save_replay(self):
        if self.app.running or not self.replay or self.app.result is None:
            self.app.status.set('Aguarde uma execucao individual com replay');return
        name=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('Sessao DES virtual','*.json')])
        if not name:return
        try:
            record=create_session(self.replay,self.app.result,self.time.get(),vars(self.camera),self.selected)
            save_session(record,name);self.app.status.set('Sessao DES salva com evidencia reproduzivel')
        except Exception as ex:self.app.status.set('Sessao recusada: '+str(ex))
    def open_replay(self):
        if self.app.running:
            self.app.status.set('Aguarde a simulacao atual');return
        name=filedialog.askopenfilename(filetypes=[('Sessao DES virtual','*.json')])
        if not name:return
        try:
            result,replay,t,camera,selected=load_session(name)
        except Exception as ex:
            self.app.status.set('Sessao recusada, estado anterior preservado: '+str(ex));return
        # Only commit UI after full native validation.
        self.app.data=replay.layout.to_dict();self.app.invalidate();self.app.refresh()
        self.app.simvars["scenario"].set("base");self.app.simvars["horizon"].set(str(replay.horizon));self.app.simvars["seed"].set(str(result["seed"]));self.app.simvars["count"].set(str(len(replay.arrivals)))
        self.app.display_result(result);self.set_replay(replay);self.camera=camera;self.selected=selected
        self.set_time(t);self.app.status.set('Sessao virtual reproduzida; nenhuma acao fisica')
    def export(self):
        if not self.scene:return
        name=filedialog.asksaveasfilename(defaultextension='.obj',filetypes=[('Cena virtual OBJ','*.obj')])
        if not name:return
        try:export_scene(self.scene,name);self.app.status.set('Cena virtual OBJ + identidade/tempo JSON exportados')
        except Exception as ex:self.app.status.set('Exportação 3D recusada: '+str(ex))

