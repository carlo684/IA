#!/usr/bin/env python3
"""Mapeia quando uma pessoa esta na tela, pelo rotulo de nome que o Meet desenha na camera.
Uso: visibilidade.py VIDEO SAIDA.json T_MINI T_CHEIA [VIDEO_MODELO]
  T_MINI / T_CHEIA: segundos de um quadro de exemplo de cada layout (0 = nao ha), tirados de VIDEO_MODELO (padrao: VIDEO).
Estados: "cheia" = camera da pessoa ocupa o quadro (imagem nitida); "mini" = a pessoa numa miniatura ao lado da tela;
         "outro" = ha um rosto na camera, mas nao e a pessoa (um colega falando); "nao" = nenhuma camera com rosto."""
import json, subprocess, sys
import cv2, numpy as np
video, saida, t_mini, t_cheia = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
modelo_video = sys.argv[5] if len(sys.argv) > 5 else video
det = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def quadro(t):
    b = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", str(t), "-i", modelo_video, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(720, 1280)
def bina(g):
    return (g > 205).astype(np.uint8) * 255
mod_mini = bina(quadro(t_mini)[428:448, 968:1026]) if t_mini else None    # "Carlo Rod" na miniatura
mod_cheia = bina(quadro(t_cheia)[690:716, 16:96]) if t_cheia else None    # idem com a camera cheia

p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", video, "-vf", "fps=0.5", "-f", "rawvideo",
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
    tile = cv2.resize(g[270:450, 962:1280], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    camera_ligada = (g[270:450, 1070:1172] < 60).mean() < 0.6   # camera desligada = faixa central escura, so com a foto de perfil pequena
    tem_rosto = camera_ligada and len(det.detectMultiScale(tile, 1.1, 5, minSize=(110, 110))) > 0
    if e == "mini" and not tem_rosto:
        e = "nao"                                # o nome aparece, mas a camera esta desligada (so a foto de perfil)
    elif e == "nao" and tem_rosto:
        e = "outro"
    est.append(e); k += 1
faixas, a = [], 0
for i in range(1, len(est) + 1):
    if i == len(est) or est[i] != est[a]:
        faixas.append({"inicio": a * 2, "fim": i * 2, "estado": est[a]})
        a = i
json.dump(faixas, open(saida, "w"), indent=0)
tot = {e: sum(f["fim"] - f["inicio"] for f in faixas if f["estado"] == e) for e in ("cheia", "mini", "outro", "nao")}
print("segundos por estado:", tot)
