#!/usr/bin/env python3
"""Monta um corte editado (versao 2). Uso: montar.py VIDEO palavras.json montagem.json SAIDA.mp4
montagem.json: {"fragmentos": [{"inicio": seg, "fim": seg}, ...]  (em qualquer ordem; a ordem da lista e a do video),
                "rosto": {"x","y","w","h"}  (area da miniatura da camera, em pixels do video original),
                "visibilidade": caminho do mapa de visibilidade.json (opcional; escolhe o que mostrar em cada peca),
                "pausa_max": 0.6}
Um fragmento pode trazer "modo": "tela" para mostrar a tela compartilhada em vez da camera (ex.: uma VSL tocando).
Os cortes caem sempre em silencio real do audio. Pausas maiores que pausa_max sao encurtadas para 0,25 s.
Saida: 1080x1920, 30 fps, H.264 + AAC, volume normalizado."""
import json, subprocess, sys

video, palavras_p, mont_p, saida = sys.argv[1:5]
P = json.load(open(palavras_p, encoding="utf-8"))
M = json.load(open(mont_p, encoding="utf-8"))

# Os pontos de corte vem do AUDIO real, nao dos tempos da transcricao (que erram em ate 0,3 s):
# mede-se o volume a cada 10 ms e so se corta dentro de silencio de verdade.
import numpy as np
t0 = max(min(f["inicio"] for f in M["fragmentos"]) - 4, 0)
t1 = max(f["fim"] for f in M["fragmentos"]) + 4
bruto = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", f"{t0:.2f}", "-t", f"{t1-t0:.2f}", "-i", video,
                        "-vn", "-sn", "-dn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(bruto, dtype=np.int16).astype(np.float32) / 32768
hop = 160
n = len(x) // hop
db = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-6)
db = np.convolve(db, np.ones(3) / 3, mode="same")
limiar = min(np.percentile(db, 20) + 8, np.percentile(db, 75) - 12)
quieto = db < limiar
sil, k = [], 0                                  # trechos de silencio (inicio, fim) em segundos da reuniao
while k < n:
    if quieto[k]:
        j = k
        while j < n and quieto[j]:
            j += 1
        if (j - k) >= 12:                       # pelo menos 0,12 s
            sil.append((t0 + k * 0.01, t0 + j * 0.01))
        k = j
    else:
        k += 1

def inicio_de_fala(t):                          # fim do silencio mais proximo de t: onde a fala comeca
    c = [s_ for s_ in sil if abs(s_[1] - t) <= 0.8]
    if not c:                                   # sem silencio por perto: recua ate a pausa anterior (ate 3 s)
        c = [s_ for s_ in sil if 0 < t - s_[1] <= 3]
    return min(c, key=lambda s_: abs(s_[1] - t))[1] if c else None
def fim_de_fala(t):                             # comeco do silencio mais proximo de t: onde a fala termina
    c = [s_ for s_ in sil if abs(s_[0] - t) <= 0.8]
    if not c:                                   # sem silencio por perto: avanca ate a pausa seguinte (ate 3 s)
        c = [s_ for s_ in sil if 0 < s_[0] - t <= 3]
    return min(c, key=lambda s_: abs(s_[0] - t))[0] if c else None

pmax = M.get("pausa_max", 0.6)
pecas, avisos, de_qual = [], [], []
for nf, fr in enumerate(M["fragmentos"]):
    a_, b_ = inicio_de_fala(fr["inicio"]), fim_de_fala(fr["fim"])
    if a_ is None:
        a_ = fr["inicio"]; avisos.append(f"inicio {fr['inicio']:.1f} nao cai em silencio")
    if b_ is None:
        b_ = fr["fim"]; avisos.append(f"fim {fr['fim']:.1f} nao cai em silencio")
    cur = a_ - 0.10
    for s0, s1 in sil:                          # pausas longas dentro do fragmento sao encurtadas para 0,25 s
        if s0 > a_ + 0.05 and s1 < b_ - 0.05 and (s1 - s0) > pmax:
            pecas.append((cur, s0 + 0.12)); de_qual.append(nf)
            cur = s1 - 0.13
    pecas.append((cur, b_ + 0.18)); de_qual.append(nf)
pecas = [(a_, b_, " ".join(w["t"] for w in P if w["i"] >= a_ - 0.1 and w["f"] <= b_ + 0.1)) for a_, b_ in pecas]

r = M["rosto"]
# ---------------------------------------------------------------------------------------------------------------
# O que mostrar em cada peca:
#   "cheia" = a camera ocupa o quadro inteiro: a janela 9:16 segue o rosto, com imagem nitida;
#   "mini"  = a camera e a miniatura ao lado da tela compartilhada: a janela 9:16 segue o rosto dentro dela;
#   "tela"  = nao ha rosto para mostrar (camera desligada) ou o que fala e a apresentacao (uma VSL tocando):
#             mostra a tela compartilhada inteira no meio, sobre fundo desfocado. Sem tela compartilhada, o quadro todo.
# A escolha vem do mapa de visibilidade; um fragmento pode forcar o modo com "modo": "tela".
import cv2, os, tempfile
CHEIA = {"x": 0, "y": 0, "w": 1280, "h": 720}
TELA = {"x": 0, "y": 0, "w": 960, "h": 720}
vis = json.load(open(M["visibilidade"])) if M.get("visibilidade") else []
def fracao(a, b, estados):
    tot = sum(max(min(b, f["fim"]) - max(a, f["inicio"]), 0) for f in vis if f["estado"] in estados)
    return tot / max(b - a, 0.01)
def modo_da_peca(k):
    a, b, _ = pecas[k]
    forcado = M["fragmentos"][de_qual[k]].get("modo")
    if forcado:
        return forcado
    if not vis:
        return "mini"
    if fracao(a, b, ("nao",)) > 0.5:
        return "tela"
    return "cheia" if fracao(a, b, ("cheia",)) > 0.5 else "mini"
modos = [modo_da_peca(k) for k in range(len(pecas))]

# passo 1: cada peca e cortada em separado (leve em memoria) e o som de cada uma dura exatamente o que a imagem dura
pasta = tempfile.mkdtemp(prefix="montar_")
det0 = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
arqs, nquadros, lista = [], [], []
for k, (a, b, _) in enumerate(pecas):
    g = {"cheia": CHEIA, "mini": r, "tela": TELA}[modos[k]]
    if modos[k] == "tela" and not M["fragmentos"][de_qual[k]].get("modo"):
        # Nao ha o dono do canal na camera. Antes de mostrar a tela, procura um rosto no quadro inteiro: pode ser um
        # colega com a camera em quadro cheio (ate na vertical). Se houver, a janela o segue, como em "cheia".
        tem = 0
        for t in (a + 0.3, (a + b) / 2, b - 0.3):
            am = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", f"{max(t, 0):.3f}", "-i", video, "-frames:v", "1",
                                 "-vf", "scale=960:540", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
            if len(am) == 960 * 540:
                gq = np.frombuffer(am, np.uint8).reshape(540, 960)
                tem += len(det0.detectMultiScale(gq, 1.1, 5, minSize=(90, 90))) > 0
        if tem >= 2:
            modos[k] = "cheia"; g = CHEIA
        elif len(am) == 960 * 540:
            # Sem rosto reconhecido. Se a imagem util e uma coluna estreita no meio do preto (camera na vertical em
            # quadro cheio, sem tela compartilhada), recorta essa coluna para ela preencher a tela.
            col = np.where(gq.mean(axis=0) > 22)[0]
            if len(col) and (col[-1] - col[0]) < 420 and (gq[:, col[0]:col[-1] + 1].mean(axis=1) > 22).mean() > 0.8:
                cx = int((col[0] + col[-1]) / 2 * 1280 / 960)
                x0 = min(max(cx - 203, 0), 1280 - 406)
                modos[k] = "cheia"; g = {"x": x0, "y": 0, "w": 406, "h": 720}
    arq = os.path.join(pasta, f"p{k:03d}.mkv")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", video,
                    "-an", "-sn", "-dn", "-map", "0:v:0", "-vf", f"fps=30,crop={g['w']}:{g['h']}:{g['x']}:{g['y']}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", arq], check=True)
    cap = cv2.VideoCapture(arq)
    nq = 0
    while cap.grab():
        nq += 1
    cap.release()
    dq = nq / 30
    wav = os.path.join(pasta, f"p{k:03d}.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{dq + 0.5:.3f}", "-i", video,
                    "-vn", "-sn", "-dn", "-map", "0:a:0",
                    "-af", f"apad,atrim=0:{dq:.4f},afade=t=in:d=0.03,afade=t=out:st={max(dq - 0.04, 0):.3f}:d=0.04",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", wav], check=True)
    arqs.append(arq); nquadros.append(nq); lista.append(f"file '{wav}'")
print("camera: " + ", ".join(f"{modos.count(m)} pecas em {nome}" for m, nome in
      (("cheia", "quadro cheio"), ("mini", "miniatura"), ("tela", "tela compartilhada")) if modos.count(m)))

open(os.path.join(pasta, "lista.txt"), "w").write("\n".join(lista))
som = os.path.join(pasta, "audio.wav")
subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(pasta, "lista.txt"),
                "-vn", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "pcm_s16le", som], check=True)
dur_audio = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", som],
                                 capture_output=True, text=True).stdout.strip() or 0)
print(f"conferencia de sincronia: imagem {sum(nquadros) / 30:.2f}s, som {dur_audio:.2f}s")

# passo 2: desenha quadro a quadro em 1080x1920 e envia para o codificador, sem guardar o video inteiro na memoria
W, H = 1080, 1920
det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
ff = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                       "-r", "30", "-i", "-", "-i", som, "-map", "0:v", "-map", "1:a",
                       "-vf", "unsharp=5:5:0.6", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                       "-movflags", "+faststart", saida], stdin=subprocess.PIPE)
achados = amostrados = 0
def acha_rosto(q):
    fx = 540 / q.shape[0]
    g = cv2.cvtColor(cv2.resize(q, None, fx=fx, fy=fx, interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    f = det.detectMultiScale(g, 1.1, 5, minSize=(90, 90))
    if len(f):
        x, y, fw, fh = max(f, key=lambda z: z[2] * z[3])
        return (x + fw / 2) / fx
    return None
try:
    for k, arq in enumerate(arqs):
        cap = cv2.VideoCapture(arq)
        fila, centro, j = [], None, 0
        while True:
            ok, q = cap.read()
            if not ok:
                break
            if modos[k] == "tela":
                fundo = cv2.resize(cv2.GaussianBlur(cv2.resize(q, (108, 192), interpolation=cv2.INTER_AREA), (0, 0), 6), (W, H),
                                   interpolation=cv2.INTER_LINEAR)
                fundo = (fundo * 0.45).astype(np.uint8)
                alt = int(W * q.shape[0] / q.shape[1]) // 2 * 2
                y0 = (H - alt) // 2
                fundo[y0:y0 + alt] = cv2.resize(q, (W, alt), interpolation=cv2.INTER_LANCZOS4)
                ff.stdin.write(fundo.tobytes())
                continue
            h, w = q.shape[:2]
            jw = int(round(h * 9 / 16)) // 2 * 2
            c = None
            if j % 3 == 0:
                amostrados += 1
                c = acha_rosto(q)
                achados += c is not None
            j += 1
            if centro is None:                  # comeco da peca: espera ate 15 quadros pelo primeiro rosto para posicionar a janela
                if c is None and len(fila) < 15:
                    fila.append(q)
                    continue
                centro = c if c is not None else w / 2
                for qa in fila:
                    x0 = int(min(max(centro - jw / 2, 0), w - jw))
                    ff.stdin.write(cv2.resize(qa[:, x0:x0 + jw], (W, H), interpolation=cv2.INTER_LANCZOS4).tobytes())
                fila = []
            elif c is not None:
                centro += (c - centro) * 0.12   # a janela segue o rosto suavemente
            x0 = int(min(max(centro - jw / 2, 0), w - jw))
            ff.stdin.write(cv2.resize(q[:, x0:x0 + jw], (W, H), interpolation=cv2.INTER_LANCZOS4).tobytes())
        for qa in fila:                         # peca curta em que nenhum rosto apareceu
            hq, wq = qa.shape[:2]
            jwq = int(round(hq * 9 / 16)) // 2 * 2
            x0 = (wq - jwq) // 2
            ff.stdin.write(cv2.resize(qa[:, x0:x0 + jwq], (W, H), interpolation=cv2.INTER_LANCZOS4).tobytes())
        cap.release()
except BrokenPipeError:
    print("ATENCAO: o codificador encerrou antes do fim da imagem")
ff.stdin.close(); ff.wait()
import shutil
shutil.rmtree(pasta, ignore_errors=True)
if amostrados:
    print(f"rosto detectado em {achados} de {amostrados} quadros amostrados")
total = sum(b - a for a, b, _ in pecas)
print(f"ok: {len(pecas)} pecas, {total:.1f}s, limiar de silencio {limiar:.0f} dB")
for av in avisos:
    print("ATENCAO:", av)
def nivel(t):
    k = int((t - t0) * 100)
    return float(db[max(k - 3, 0):k + 3].mean())
for (a, b, t), m in zip(pecas, modos):
    print(f"  {a:.2f}-{b:.2f} [{m}] | volume no corte: entrada {nivel(a):.0f} dB, saida {nivel(b):.0f} dB | {t}")
