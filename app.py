"""OFICINA DE FABRICAS, candidato 1.2.0; entrada desktop original preservada."""
import argparse,json
def main():
    parser=argparse.ArgumentParser(description="Oficina de Fabricas P06 - virtual")
    parser.add_argument("--version",action="version",version="OFICINA DE FABRICAS 1.2.0 candidato")
    parser.add_argument("--verify-session",metavar="JSON",help="verifica sessao DES local sem interface")
    args=parser.parse_args()
    if args.verify_session:
        from fconstrutor.session import load_session
        result,replay,t,camera,selected=load_session(args.verify_session)
        print(json.dumps({"verified":True,"time":t,"replay_sha":replay.digest,"states":replay.seek(t)["counts"],"final":result["states"]}))
    else:
        from fconstrutor.ui import main as desktop
        desktop()
if __name__=="__main__":main()
