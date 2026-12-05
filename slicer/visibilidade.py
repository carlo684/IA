#!/usr/bin/env python3
"""Mapeia quando uma pessoa esta na tela, pelo rotulo de nome que o Meet desenha na camera.
Uso: visibilidade.py VIDEO SAIDA.json T_MINI T_CHEIA   (segundos de um quadro de exemplo de cada layout; 0 = nao ha)
Estados: "cheia" = camera ocupa o quadro (imagem nitida); "mini" = miniatura ao lado da tela compartilhada."""
import json, subprocess, sys
import cv2, numpy as np
video, saida, t_mini, t_cheia = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])

def quadro(t):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(720, 1280)
def bina(g):
    return (g > 205).astype(np.uint8) * 255
mod_mini = bina(quadro(t_mini)[428:448, 968:1026]) if t_mini else None    # "Carlo Rod" na miniatura
mod_cheia = bina(quadro(t_cheia)[690:716, 16:96]) if t_cheia else None    # idem com a camera cheia

p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", video, "-vf", "fps=0.5", "-f", "rawvideo",
                      "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
est, k = [], 0
while True:
    b = p.stdout.read(1280 * 720)
    if len(b) < 1280 * 720:
        break
    g = np.frombuffer(b, np.uint8).reshape(720, 1280)
    e = "nao"
    if mod_cheia is not None and cv2.matchTemplate(bina(g[680:720, 0:220]), mod_cheia, cv2.TM_CCOEFF_NORMED).max() > 0.6:
        e = "cheia"
    elif mod_mini is not None and cv2.matchTemplate(bina(g[410:462, 960:1280]), mod_mini, cv2.TM_CCOEFF_NORMED).max() > 0.6:
        e = "mini"
    est.append(e); k += 1
faixas, a = [], 0
for i in range(1, len(est) + 1):
    if i == len(est) or est[i] != est[a]:
        faixas.append({"inicio": a * 2, "fim": i * 2, "estado": est[a]})
        a = i
json.dump(faixas, open(saida, "w"), indent=0)
tot = {e: sum(f["fim"] - f["inicio"] for f in faixas if f["estado"] == e) for e in ("cheia", "mini", "nao")}
print("segundos por estado:", tot)
