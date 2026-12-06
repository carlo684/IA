"""Mapeia o que a camera mostra ao longo de uma gravacao do Google Meet, de 2 em 2 segundos.
Uso: visibilidade.py VIDEO SAIDA.json PASTA_MODELOS
     visibilidade.py --criar-modelos VIDEO T_MINI T_CHEIA PASTA_MODELOS
PASTA_MODELOS guarda duas imagens pequenas do rotulo com o nome do dono do canal, como o Meet o desenha:
mini.png (camera em miniatura, ao lado da tela compartilhada) e cheia.png (camera em quadro cheio).
Para cria-las, indique um segundo de um video em que cada situacao aparece (0 = nao ha).
Estados: "cheia" = camera do dono ocupa o quadro (imagem nitida); "mini" = o dono numa miniatura ao lado da tela;
         "outro" = ha um rosto na camera, mas nao e o dono (um colega falando);
         "nao" = nenhuma camera com rosto (desligada, ou apontada para outra coisa)."""
import json, os, subprocess, sys
import cv2, numpy as np

def bina(g):
    return (g > 205).astype(np.uint8) * 255
def quadro(video, t):
    b = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(720, 1280)

if sys.argv[1] == "--criar-modelos":
    video, t_mini, t_cheia, pasta = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    os.makedirs(pasta, exist_ok=True)
    if t_mini:
        cv2.imwrite(os.path.join(pasta, "mini.png"), bina(quadro(video, t_mini)[428:448, 968:1026]))
    if t_cheia:
        cv2.imwrite(os.path.join(pasta, "cheia.png"), bina(quadro(video, t_cheia)[690:716, 16:96]))
    print("modelos gravados em", pasta, os.listdir(pasta)); sys.exit(0)

video, saida, pasta = sys.argv[1], sys.argv[2], sys.argv[3]
def modelo(nome):
    c = os.path.join(pasta, nome)
    return cv2.imread(c, cv2.IMREAD_GRAYSCALE) if os.path.exists(c) else None
mod_mini, mod_cheia = modelo("mini.png"), modelo("cheia.png")
det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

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
    if e == "cheia":                             # o nome aparece em quadro cheio: so vale se houver um rosto de verdade
        peq = cv2.resize(g, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        if len(det.detectMultiScale(peq, 1.1, 5, minSize=(70, 70))) == 0:
            est.append("nao"); k += 1
            continue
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
