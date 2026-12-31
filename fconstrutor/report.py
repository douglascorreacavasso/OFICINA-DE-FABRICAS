"""Exportações locais explícitas de provas virtuais; não escreve sem destino."""
import csv,json,pathlib
def write_json(result,path):
    p=pathlib.Path(path);p.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
def write_csv(result,path):
    if "stations" in result:rows=result["stations"]
    elif "rows" in result:rows=[{k:v for k,v in x.items() if k!="results"} for x in result["rows"]]
    else:raise ValueError("resultado sem tabela")
    if not rows:raise ValueError("tabela vazia")
    with pathlib.Path(path).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
