#!/usr/bin/env python3
"""Aplica as tarjas pedidas pela inspecao e entrega o video.
Uso: tarjar.py PASTA_LOCAL NUMERO [tarjas.json]
Le PASTA_LOCAL/inspecionar.json (gravado pelo produzir.py). tarjas.json e uma lista de
{"x","y","w","h","inicio","fim","motivo"}: retangulo nas coordenadas dos quadros de inspecao (540x960) e intervalo
em segundos do video. Sem arquivo, ou com lista vazia, o video e entregue como esta.
O texto ao lado do video ganha uma linha dizendo o que foi coberto. Depois envia os dois arquivos para o Drive."""
import json, os, subprocess, sys
local, numero = sys.argv[1], int(sys.argv[2])
item = next(i for i in json.load(open(os.path.join(local, "inspecionar.json"), encoding="utf-8")) if i["numero"] == numero)
tarjas = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 and os.path.exists(sys.argv[3]) else []
video = item["video"]
if tarjas:
    f = ",".join(f"drawbox=x={int(t['x'] * 2)}:y={int(t['y'] * 2)}:w={int(t['w'] * 2)}:h={int(t['h'] * 2)}:color=black:t=fill:"
                 f"enable='between(t,{max(float(t['inicio']) - 1, 0):.2f},{float(t['fim']) + 1:.2f})'" for t in tarjas)
    novo = video[:-4] + ".tarjado.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", video, "-vf", f, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", novo], check=True)
    os.replace(novo, video)
with open(item["texto"], "a", encoding="utf-8") as t:
    if tarjas:
        t.write("\nTARJAS APLICADAS PELO ROBO (confira se cobriram tudo):\n" + "\n".join(
            f"- de {x['inicio']}s a {x['fim']}s: {x.get('motivo', '')}" for x in tarjas) + "\n")
    else:
        t.write("\nINSPECAO DA TELA: o robo olhou um quadro a cada 2 segundos e nao viu senha nem dado de cliente. "
                "Um dado que apareca por menos de 2 segundos pode ter passado.\n")
for origem, ext in ((video, "mp4"), (item["texto"], "txt")):
    subprocess.run(["rclone", "copyto", origem, "--drive-root-folder-id", os.environ["CORTES_PASTA_SAIDA"], f"robo:{item['destino']}.{ext}"],
                   stdin=subprocess.DEVNULL, capture_output=True)
print(f"entregue: {os.path.basename(video)} com {len(tarjas)} tarja(s)")
