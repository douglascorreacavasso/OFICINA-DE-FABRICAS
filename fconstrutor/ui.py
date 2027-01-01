"""Desktop P06; três mesas de operação local com parâmetros declarados."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
import json,threading,queue
from copy import deepcopy
from .model import validate_layout,propose_layouts,Station,number,integer,capacity_alternative,validation_backend
from .simulation import simulate,compare_layouts,demand
from .fixtures import demo_layout,scenario
from .report import write_json,write_csv
from .replay import Tape
from .session import mixed_demand
from .replay_view import ReplayView
BG="#101922";SURFACE="#172832";INK="#e3f5f4";ACCENT="#81eecc";MUTED="#8faeb4";WARN="#ffd589";LINE="#345668"
def fmt(v):return "—" if v is None else f"{v:.3f}" if isinstance(v,float) else str(v)
class FactoryApp:
    def __init__(self,root,visible=True):
        self.root=root;self.data=demo_layout();self.result=None;self.cards=[];self.worker_queue=queue.Queue();self.running=False;self.revision=0
        root.title("FCONSTRUTOR · Simulação virtual");root.geometry("1120x760");root.minsize(900,620);root.configure(bg=BG)
        root.overrideredirect(True);self.maxed=False;self.geometry_saved=None
        try:self.icon=tk.PhotoImage(file=str(Path(__file__).resolve().parents[1]/"assets"/"P06-ICON.png"));root.iconphoto(True,self.icon)
        except tk.TclError:self.icon=None
        self._style();self.status=tk.StringVar(value="Pronto · somente simulação virtual · nenhuma planta conectada")
        header=tk.Frame(root,bg=SURFACE,pady=8);header.pack(fill="x")
        label=tk.Label(header,text="OFICINA DE FÁBRICAS  |  Bancada civil virtual",font=("Segoe UI",15,"bold"),fg=ACCENT,bg=SURFACE);label.pack(side="left",padx=15)
        tk.Label(header,text="P06 · Layout  •  Fluxo  •  Indicadores",fg=MUTED,bg=SURFACE,font=("Segoe UI",10)).pack(side="left")
        for text,fn in [("×",root.destroy),("□",self.toggle_max),("−",self.minimize)]:ttk.Button(header,text=text,command=fn,width=3).pack(side="right",padx=3)
        for obj in (header,label):
            obj.bind("<ButtonPress-1>",self.drag_start);obj.bind("<B1-Motion>",self.drag)
        self.nb=ttk.Notebook(root);self.nb.pack(fill="both",expand=True,padx=12,pady=(8,4))
        self.map_tab=ttk.Frame(self.nb,padding=10);self.flow_tab=ttk.Frame(self.nb,padding=10);self.sim_tab=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.map_tab,text="01 · Mapa de fábrica");self.nb.add(self.flow_tab,text="02 · Estações e fluxo");self.nb.add(self.sim_tab,text="03 · Simulação e relatórios")
        self._map_ui();self._flow_ui();self._sim_ui()
        self.replay_tab=ttk.Frame(self.nb,padding=10);self.nb.add(self.replay_tab,text="04 · Ambiente 3D / Replay");self.replay_view=ReplayView(self.replay_tab,self)
        tk.Label(root,textvariable=self.status,bg=SURFACE,fg=ACCENT,anchor="w",font=("Segoe UI",10),padx=12,pady=6).pack(fill="x")
        self.refresh();self.root.after(100,self._poll)
        if not visible:root.withdraw()
    def _style(self):
        s=ttk.Style(self.root);s.theme_use("clam")
        s.configure(".",background=BG,foreground=INK,font=("Segoe UI",10))
        s.configure("TFrame",background=BG);s.configure("TLabelframe",background=BG,foreground=ACCENT,bordercolor=LINE);s.configure("TLabelframe.Label",background=BG,foreground=ACCENT)
        s.configure("TButton",background=SURFACE,foreground=INK,relief="flat",borderwidth=1,bordercolor=LINE,padding=7)
        s.map("TButton",background=[("active","#294b52"),("disabled","#15232a")],foreground=[("disabled",MUTED)])
        s.configure("TEntry",fieldbackground=SURFACE,foreground=INK,insertcolor=INK);s.configure("TCombobox",fieldbackground=SURFACE,foreground=INK,selectbackground=SURFACE,selectforeground=INK)
        s.configure("TNotebook",background=BG,borderwidth=0);s.configure("TNotebook.Tab",background=SURFACE,foreground=MUTED,padding=(15,9));s.map("TNotebook.Tab",background=[("selected","#244047")],foreground=[("selected",ACCENT)])
        s.configure("Treeview",background=SURFACE,fieldbackground=SURFACE,foreground=INK,rowheight=27);s.configure("Treeview.Heading",background="#26434b",foreground=ACCENT);s.map("Treeview",background=[("selected","#2d5860")])
    def drag_start(self,e):self._dx=e.x_root-self.root.winfo_x();self._dy=e.y_root-self.root.winfo_y()
    def drag(self,e):
        if not self.maxed:self.root.geometry(f"+{e.x_root-self._dx}+{e.y_root-self._dy}")
    def toggle_max(self):
        if self.maxed:self.root.geometry(self.geometry_saved);self.maxed=False
        else:self.geometry_saved=self.root.geometry();self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()-48}+0+0");self.maxed=True
    def minimize(self):
        self.root.overrideredirect(False);self.root.iconify();self.root.bind("<Map>",lambda e:self.root.after(0,lambda:self.root.overrideredirect(True)),add="+")
    def text(self,parent,height=8):
        return tk.Text(parent,height=height,bg=SURFACE,fg=INK,insertbackground=INK,relief="flat",font=("Consolas",10),wrap="none",padx=8,pady=8)
    def _map_ui(self):
        row=ttk.Frame(self.map_tab);row.pack(fill="x")
        self.roomvars={k:tk.StringVar() for k in ("width","height","ex","ey","sx","sy")}
        for k,title in (("width","Largura virtual"),("height","Altura virtual"),("ex","Entrada X"),("ey","Entrada Y"),("sx","Saída X"),("sy","Saída Y")):
            ttk.Label(row,text=title).pack(side="left",padx=(4,2));ttk.Entry(row,textvariable=self.roomvars[k],width=6).pack(side="left",padx=2)
        ttk.Button(row,text="Atualizar área",command=self.update_room).pack(side="left",padx=5)
        btn=ttk.Frame(self.map_tab);btn.pack(fill="x",pady=8)
        ttk.Button(btn,text="Importar layout JSON",command=self.import_layout).pack(side="left",padx=3)
        ttk.Button(btn,text="Salvar layout JSON",command=self.save_layout).pack(side="left",padx=3)
        ttk.Button(btn,text="Propor Linha / L / U",command=self.alternatives).pack(side="left",padx=3)
        self.choice=ttk.Combobox(btn,state="readonly",width=32);self.choice.pack(side="left",padx=4)
        ttk.Button(btn,text="Aplicar candidato",command=self.choose_layout).pack(side="left")
        self.map_label=ttk.Label(self.map_tab,text="");self.map_label.pack(fill="x")
        self.canvas=tk.Canvas(self.map_tab,bg=SURFACE,highlightthickness=1,highlightbackground=LINE);self.canvas.pack(fill="both",expand=True,pady=(6,0));self.canvas.bind("<Configure>",lambda e:self.draw_map())
    def _flow_ui(self):
        row=ttk.Frame(self.flow_tab);row.pack(fill="both",expand=True)
        left=ttk.Frame(row);left.pack(side="left",fill="both",expand=True,padx=(0,8));right=ttk.Frame(row);right.pack(side="left",fill="both",expand=True)
        self.table=ttk.Treeview(left,columns=("cap","fila","serv","xy"),show="tree headings",height=9);self.table.heading("#0",text="Estação");self.table.column("#0",width=125)
        for k,t in (("cap","Capacidade"),("fila","Fila"),("serv","Serviço"),("xy","Posição")):self.table.heading(k,text=t);self.table.column(k,width=74)
        self.table.pack(fill="both",expand=True);self.table.bind("<<TreeviewSelect>>",self.station_selected)
        form=ttk.LabelFrame(left,text="Editar/inserir estação declarada",padding=8);form.pack(fill="x",pady=6)
        fields=[("id","ID"),("capacity","Capacidade"),("queue_limit","Limite fila"),("kind","Distribuição"),("value","Valor / mín"),("max","Máximo uniform"),("x","X"),("y","Y"),("width","Larg."),("height","Alt."),("cost_units","Custo virtual")]
        self.stationvars={k:tk.StringVar() for k,_ in fields}
        for idx,(k,title) in enumerate(fields):
            a,b=divmod(idx,3);ttk.Label(form,text=title).grid(row=a*2,column=b,sticky="w")
            q=ttk.Combobox(form,textvariable=self.stationvars[k],values=["fixed","uniform","exponential"],state="readonly",width=13) if k=="kind" else ttk.Entry(form,textvariable=self.stationvars[k],width=15)
            q.grid(row=a*2+1,column=b,sticky="ew",padx=3,pady=2)
        ttk.Button(form,text="Salvar estação",command=self.station_save).grid(row=8,column=0,sticky="ew")
        ttk.Button(form,text="Nova estação",command=self.station_new).grid(row=8,column=1,sticky="ew")
        ttk.Button(form,text="Remover estação",command=self.station_remove).grid(row=8,column=2,sticky="ew")
        ttk.Label(right,text="Ligações + rotas declaradas (JSON editável)").pack(anchor="w")
        self.flowtext=self.text(right);self.flowtext.pack(fill="both",expand=True)
        row=ttk.Frame(right);row.pack(fill="x",pady=6)
        ttk.Button(row,text="Aplicar fluxo",command=self.flow_apply).pack(side="left",padx=3)
        ttk.Button(row,text="Validar layout e DAG",command=self.validate_current).pack(side="left",padx=3)
        ttk.Label(right,text="Capacidade 0 = recurso virtual indisponível. Demora e custo não são medidas físicas.",wraplength=430).pack(fill="x")
        self.station_new()
    def _sim_ui(self):
        row=ttk.Frame(self.sim_tab);row.pack(fill="x")
        self.simvars={"scenario":tk.StringVar(value="base"),"kind":tk.StringVar(value="uniforme"),"horizon":tk.StringVar(value="60"),"count":tk.StringVar(value="30"),"interval":tk.StringVar(value="1.5"),"seed":tk.StringVar(value="42"),"seeds":tk.StringVar(value="50")}
        for k,title in (("scenario","Cenário"),("kind","Demanda"),("horizon","Horizonte min v."),("count","Chegadas"),("interval","Intervalo"),("seed","Seed"),("seeds","Sementes A/B")):
            col=ttk.Frame(row);col.pack(side="left",padx=5)
            ttk.Label(col,text=title).pack(anchor="w")
            if k in ("scenario","kind"):ttk.Combobox(col,textvariable=self.simvars[k],values=["base","gargalo","indisponivel","variavel","capacidade"] if k=="scenario" else ["uniforme","variavel","poisson"],state="readonly",width=15).pack()
            else:ttk.Entry(col,textvariable=self.simvars[k],width=9).pack()
        row=ttk.Frame(self.sim_tab);row.pack(fill="x",pady=8)
        self.runbtn=ttk.Button(row,text="Executar simulação",command=lambda:self.run(False));self.runbtn.pack(side="left",padx=3)
        self.comparebtn=ttk.Button(row,text="Comparar layouts / Pareto",command=lambda:self.run(True));self.comparebtn.pack(side="left",padx=3)
        self.capbtn=ttk.Button(row,text="+1 capacidade (estação selecionada)",command=lambda:self.run("capacity"));self.capbtn.pack(side="left",padx=3)
        ttk.Button(row,text="Exportar relatório JSON",command=lambda:self.export_result("json")).pack(side="left",padx=3);ttk.Button(row,text="Exportar tabela CSV",command=lambda:self.export_result("csv")).pack(side="left",padx=3)
        self.mix_routes=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text="Alternar todas as rotas",variable=self.mix_routes).pack(side="left",padx=3)
        self.metrics=tk.StringVar(value="Sem resultados · execute um cenário")
        ttk.Label(self.sim_tab,textvariable=self.metrics,font=("Segoe UI",11,"bold"),wraplength=1000).pack(fill="x",pady=6)
        self.metric_tree=ttk.Treeview(self.sim_tab,columns=("a","b","c","d","e"),show="tree headings",height=9);self.metric_tree.heading("#0",text="Estação / alternativa");self.metric_tree.column("#0",width=210)
        for k in ("a","b","c","d","e"):self.metric_tree.heading(k,text=k);self.metric_tree.column(k,width=120)
        self.metric_tree.pack(fill="both",expand=True)
        self.resulttext=self.text(self.sim_tab,6);self.resulttext.pack(fill="x",pady=6)
    def invalidate(self):
        self.revision+=1;self.replay_view.set_layout(self.data);self.result=None;self.metrics.set("Layout alterado · execute novamente");self.metric_tree.delete(*self.metric_tree.get_children());self.resulttext.delete("1.0","end")
    def refresh(self):
        d=self.data
        for k,v in (("width",d["room"]["width"]),("height",d["room"]["height"]),("ex",d["entrada"][0]),("ey",d["entrada"][1]),("sx",d["saida"][0]),("sy",d["saida"][1])):self.roomvars[k].set(v)
        self.table.delete(*self.table.get_children())
        for s in d["stations"]:self.table.insert("", "end", iid=s["id"],text=s["id"],values=(s["capacity"],s["queue_limit"],s["service_distribution"]["kind"],f'{s["x"]},{s["y"]}'))
        self.flowtext.delete("1.0","end");self.flowtext.insert("1.0",json.dumps({"edges":d["edges"],"routes":d["routes"],"delay_per_m_virtual":d.get("delay_per_m_virtual",0),"distance_cost_factor":d.get("distance_cost_factor",0)},ensure_ascii=False,indent=2))
        self.draw_map()
        if self.replay_view.replay is None:self.replay_view.set_layout(d)
        try:
            l=validate_layout(d);self.map_label.config(text=f"{l.name}  •  {len(l.stations)} estações  •  área {l.width*l.height:.1f} m² virtuais  •  distância {l.total_distance():.2f}  •  custo {l.cost():.2f}")
            self.status.set("Layout válido · ARGOS AABB + SENTINELA DAG consultados")
        except ValueError as e:self.status.set("Rascunho inválido: "+str(e))
    def draw_map(self):
        c=self.canvas;c.delete("all");w=max(100,c.winfo_width());h=max(100,c.winfo_height());d=self.data;rw,rh=d["room"]["width"],d["room"]["height"]
        if not rw or not rh:return
        scale=max(.1,min((w-60)/rw,(h-60)/rh));ox=(w-rw*scale)/2;oy=(h-rh*scale)/2
        xy=lambda x,y:(ox+x*scale,oy+y*scale)
        c.create_rectangle(*xy(0,0),*xy(rw,rh),outline=ACCENT,width=2)
        by={s["id"]:s for s in d["stations"]}
        for edge in d["edges"]:
            if edge["source"] not in by or edge["target"] not in by:continue
            a,b=by[edge["source"]],by[edge["target"]];ax,ay=xy(a["x"]+a["width"]/2,a["y"]+a["height"]/2);bx,by0=xy(b["x"]+b["width"]/2,b["y"]+b["height"]/2)
            c.create_line(ax,ay,bx,by0,width=2,arrow="last",fill="#68a9b5",dash=(5,3) if edge.get("kind")=="sem_esteira" else ())
        for s in d["stations"]:
            x,y=xy(s["x"],s["y"]);x2,y2=xy(s["x"]+s["width"],s["y"]+s["height"])
            c.create_rectangle(x,y,x2,y2,fill="#23414a" if s["capacity"] else "#51353b",outline=ACCENT if s["capacity"] else WARN,width=2)
            c.create_text((x+x2)/2,(y+y2)/2,text=s["id"]+"\ncap "+str(s["capacity"])+" · fila "+str(s["queue_limit"]),fill=INK,font=("Segoe UI",9),width=max(30,x2-x-8))
        for point,label in ((d["entrada"],"ENTRADA"),(d["saida"],"SAÍDA")):
            x,y=xy(*point);c.create_oval(x-5,y-5,x+5,y+5,fill=WARN,outline="");c.create_text(x+7,y-12,text=label,anchor="w",fill=WARN,font=("Segoe UI",9,"bold"))
    def update_room(self):
        try:
            r={k:number(float(v.get()),k) for k,v in self.roomvars.items()};d=deepcopy(self.data);d["room"]={"width":r["width"],"height":r["height"]};d["entrada"]=[r["ex"],r["ey"]];d["saida"]=[r["sx"],r["sy"]];validate_layout(d);self.data=d;self.invalidate();self.refresh()
        except Exception as e:self.status.set("Área recusada: "+str(e))
    def import_layout(self):
        path=filedialog.askopenfilename(filetypes=[("Layout JSON","*.json")])
        if not path:return
        try:
            p=Path(path)
            if p.stat().st_size>1000000:raise ValueError("layout acima de 1 MB")
            self.data=validate_layout(json.loads(p.read_text(encoding="utf-8-sig"))).to_dict();self.invalidate();self.refresh()
        except Exception as e:self.status.set("Importação recusada: "+str(e))
    def save_layout(self):
        try:
            d=validate_layout(self.data).to_dict();p=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Layout JSON","*.json")])
            if p:write_json(d,p);self.status.set("Layout salvo")
        except Exception as e:self.status.set(str(e))
    def alternatives(self):
        try:
            self.cards=propose_layouts(self.data);self.choice["values"]=[x["name"]+(" • apto" if x["valido"] else " • fora do limite") for x in self.cards];self.choice.current(0);self.status.set("Alternativas virtuais avaliadas por ARGOS/SENTINELA")
        except Exception as e:self.status.set(str(e))
    def choose_layout(self):
        if self.choice.current()<0:return
        c=self.cards[self.choice.current()]
        if not c["valido"]:self.status.set(c["motivo"]);return
        self.data=deepcopy(c["layout"]);self.invalidate();self.refresh()
    def station_new(self):
        self.edit_id=None
        for k,v in {"id":"nova_estacao","capacity":"1","queue_limit":"8","kind":"fixed","value":"2","max":"3","x":"0.5","y":"0.5","width":"1","height":"1","cost_units":"5"}.items():self.stationvars[k].set(v)
    def station_selected(self,e=None):
        sel=self.table.selection()
        if not sel:return
        s=next(x for x in self.data["stations"] if x["id"]==sel[0]);self.edit_id=s["id"];dist=s["service_distribution"]
        for k in ("id","capacity","queue_limit","x","y","width","height","cost_units"):self.stationvars[k].set(s.get(k,0))
        self.stationvars["kind"].set(dist["kind"]);self.stationvars["value"].set(dist.get("value",dist.get("min",dist.get("mean"))));self.stationvars["max"].set(dist.get("max",dist.get("value",dist.get("mean",0))))
    def station_save(self):
        try:
            q={k:v.get() for k,v in self.stationvars.items()};k=q["kind"];dist={"kind":k}
            if k=="fixed":dist["value"]=float(q["value"])
            elif k=="uniform":dist.update({"min":float(q["value"]),"max":float(q["max"])})
            else:dist["mean"]=float(q["value"])
            d={"id":q["id"],"capacity":int(q["capacity"]),"queue_limit":int(q["queue_limit"]),"service_distribution":dist,**{k:float(q[k]) for k in ("x","y","width","height","cost_units")}}
            s=Station.from_dict(d)
            if s.id!=self.edit_id and any(x["id"]==s.id for x in self.data["stations"]):raise ValueError("ID já existe")
            if self.edit_id and s.id!=self.edit_id:raise ValueError("Para renomear, crie novo ID e ajuste rotas")
            if self.edit_id:self.data["stations"]=[d if x["id"]==self.edit_id else x for x in self.data["stations"]]
            else:self.data["stations"].append(d)
            self.invalidate();self.refresh()
        except Exception as e:self.status.set(str(e))
    def station_remove(self):
        if not self.edit_id:return
        if not messagebox.askyesno("Rascunho","Remover a estação e revisar as rotas?"):return
        self.data["stations"]=[x for x in self.data["stations"] if x["id"]!=self.edit_id];self.station_new();self.invalidate();self.refresh()
    def flow_apply(self):
        try:
            d=json.loads(self.flowtext.get("1.0","end"));assert set(d)=={"edges","routes","delay_per_m_virtual","distance_cost_factor"},"Campos de fluxo obrigatórios"
            q={**self.data,**d};self.data=validate_layout(q).to_dict();self.invalidate();self.refresh()
        except Exception as e:self.status.set("Fluxo recusado: "+str(e))
    def validate_current(self):
        try:validate_layout(self.data);self.status.set("Layout, ligações, rotas e área válidos | "+validation_backend())
        except ValueError as e:self.status.set(str(e))
    def run(self,comparison):
        if self.running:return
        try:
            q={k:v.get() for k,v in self.simvars.items()};lay=validate_layout(self.data).to_dict()
            if q["scenario"]!="base" and len(lay["stations"])<2:raise ValueError("cenário demonstrativo exige duas estações")
            lay=scenario(q["scenario"],lay);h=float(q["horizon"]);n=int(q["count"]);interval=float(q["interval"]);seed=int(q["seed"]);ns=int(q["seeds"])
            number(h,"horizonte",1e-6);integer(n,"chegadas",0,10000);number(interval,"intervalo",1e-6);integer(seed,"seed",0,2**32-1);integer(ns,"sementes",1,200)
            if q["scenario"]=="variavel":q["kind"]="variavel"
            alts=[lay]
            if comparison=="capacity":
                sel=self.table.selection()
                if len(sel)!=1:raise ValueError("Selecione uma estação na aba 02")
                alts.append(capacity_alternative(lay,sel[0]))
            elif comparison:
                for item in propose_layouts(lay):
                    if item["valido"]:
                        d=item["layout"]
                        if d["name"]==lay["name"]:d["name"]+=" (alternativa)"
                        alts.append(d)
                if len(alts)<2:raise ValueError("nenhuma alternativa cabe na área virtual")
            rev=self.revision;mix=self.mix_routes.get()
            self.running=True;self.runbtn.state(["disabled"]);self.comparebtn.state(["disabled"]);self.capbtn.state(["disabled"]);self.status.set("Simulando eventos virtuais…")
            def work():
                try:
                    source=lambda s:(mixed_demand if mix else demand)(lay,h,n,s,q["kind"],interval)
                    replay=None
                    if comparison:
                        out=compare_layouts(alts,[seed+i for i in range(ns)],source,h)
                        if comparison=="capacity":
                            out["intervention"]={"station_id":sel[0],"capacity_increment":1,"cost_assumption":"custos originais mantidos apenas para isolar capacidade; custo marginal desconhecido","physical_control":False}
                            out["pareto_candidates"]=[];out["comparison_eligible"]=False
                            out["reason"]="Experimento isolado: custo marginal desconhecido, sem recomendação econômica."

                    else:
                        arrivals=source(seed);tape=Tape() if len(arrivals)<=2000 else None
                        out=simulate(lay,arrivals,seed,h,trace_sink=tape)
                        if tape is not None:replay=tape.seal(lay,arrivals,out)
                    self.worker_queue.put((out,replay,None,rev))
                except Exception as e:self.worker_queue.put((None,None,str(e),rev))
            threading.Thread(target=work,daemon=True).start()
        except Exception as e:self.status.set(str(e))
    def _poll(self):
        try:
            r,replay,err,rev=self.worker_queue.get_nowait();self.running=False;self.runbtn.state(["!disabled"]);self.comparebtn.state(["!disabled"]);self.capbtn.state(["!disabled"])
            if rev!=self.revision:self.status.set("Layout alterado durante simulação · execute novamente")
            elif err:self.status.set("Simulação recusada: "+err)
            else:
                self.display_result(r)
                if replay is None:self.replay_view.set_layout(self.data)
                else:self.replay_view.set_replay(replay)
        except queue.Empty:pass
        self.root.after(100,self._poll)
    def display_result(self,r):
        self.result=r;self.metric_tree.delete(*self.metric_tree.get_children());self.resulttext.delete("1.0","end")
        if "stations" in r:
            s=r["states"];self.metrics.set(f'Concluídos {s["completed"]} | descartes {s["dropped"]} | em processo {s["queued"]+s["in_service"]+s["in_transit"]} | vazão {fmt(r["throughput_per_virtual_min"])} / min virtual | espera p95 {fmt(r["wait_p95"])}')
            titles=["Chegadas","Concluídos","Fila máx.","Utilização %","Descartes"]
            for x in r["stations"]:self.metric_tree.insert("","end",text=x["id"],values=(x["arrived"],x["completed_visits"],x["max_queue"],fmt(x["utilization"]*100) if x["utilization"] is not None else "indisponível",x["dropped"]))
            self.resulttext.insert("1.0",json.dumps({"backend":validation_backend(),"invariantes":r["invariants"],"pressão_virtual":r["pressure_candidates"],"seed":r["seed"],"digest":r["event_digest"]},ensure_ascii=False,indent=2))
        else:
            titles=["Vazão média","p95 média","Custo virtual","Descartes","Sementes"]
            for x in r["rows"]:self.metric_tree.insert("","end",text=x["name"],values=(fmt(x["mean_throughput"]),fmt(x["mean_p95_wait"]),fmt(x["cost_virtual"]),fmt(x["mean_drops"]),x["seeds"]))
            self.metrics.set("Pareto virtual: "+(", ".join(r["pareto_candidates"]) or "não elegível")+" | "+r["reason"])
            self.resulttext.insert("1.0",json.dumps({"backend":r.get("validation_backend"),"intervencao":r.get("intervention"),"deltas_pareados":r.get("paired_deltas",[]),"mesmas_seeds":r["same_seed"],"mesmas_chegadas":r["same_arrivals_per_seed"],"candidatos":r["pareto_candidates"],"limite":r["reason"]},ensure_ascii=False,indent=2))
        for k,t in zip(("a","b","c","d","e"),titles):self.metric_tree.heading(k,text=t)
        self.status.set("Resultado virtual disponível · nenhum controle físico")
    def export_result(self,kind):
        if self.result is None:self.status.set("Execute uma simulação");return
        p=filedialog.asksaveasfilename(defaultextension="."+kind,filetypes=[(kind.upper(),"*."+kind)])
        if p:
            try:(write_json if kind=="json" else write_csv)(self.result,p);self.status.set("Relatório exportado")
            except Exception as e:self.status.set("Exportação falhou: "+str(e))
def main():
    root=tk.Tk();FactoryApp(root);root.mainloop()
