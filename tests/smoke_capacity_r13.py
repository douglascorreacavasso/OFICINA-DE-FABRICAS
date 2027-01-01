import tkinter as tk,time
from fconstrutor.ui import FactoryApp
root=tk.Tk();root.withdraw()
app=FactoryApp(root,visible=False)
try:
    app.simvars["seeds"].set("3")
    app.run("capacity");assert "Selecione" in app.status.get()
    app.table.selection_set(app.data["stations"][0]["id"])
    app.run("capacity")
    end=time.monotonic()+10
    while app.running and time.monotonic()<end:
        root.update();time.sleep(.02)
    assert not app.running and app.result is not None,app.status.get()
    assert app.result["same_arrivals_per_seed"]
    assert len(app.result["paired_deltas"])==1
    assert not app.result["comparison_eligible"] and not app.result["pareto_candidates"]
    assert "deltas_pareados" in app.resulttext.get("1.0","end")
    assert app.comparebtn.instate(["!disabled"])
    assert app.capbtn.instate(["!disabled"])
    print("GUI 7/7: guarda de seleção, worker real, resultado emparelhado e controles restaurados")
finally:root.destroy()
