#!/usr/bin/env python3
"""Monta um corte editado (versao 2). Uso: montar.py VIDEO palavras.json montagem.json SAIDA.mp4
montagem.json: {"fragmentos": [{"inicio": seg, "fim": seg}, ...]  (em qualquer ordem; a ordem da lista e a do video),
                "rosto": {"x","y","w","h"}  (area da camera de quem fala, em pixels do video original),
                "pausa_max": 0.6}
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
pecas, avisos = [], []
for fr in M["fragmentos"]:
    a_, b_ = inicio_de_fala(fr["inicio"]), fim_de_fala(fr["fim"])
    if a_ is None:
        a_ = fr["inicio"]; avisos.append(f"inicio {fr['inicio']:.1f} nao cai em silencio")
    if b_ is None:
        b_ = fr["fim"]; avisos.append(f"fim {fr['fim']:.1f} nao cai em silencio")
    cur = a_ - 0.10
    for s0, s1 in sil:                          # pausas longas dentro do fragmento sao encurtadas para 0,25 s
        if s0 > a_ + 0.05 and s1 < b_ - 0.05 and (s1 - s0) > pmax:
            pecas.append((cur, s0 + 0.12))
            cur = s1 - 0.13
    pecas.append((cur, b_ + 0.18))
pecas = [(a_, b_, " ".join(w["t"] for w in P if w["i"] >= a_ - 0.1 and w["f"] <= b_ + 0.1)) for a_, b_ in pecas]

r = M["rosto"]
# Com um mapa de visibilidade, cada peca usa a camera certa: quadro cheio quando a camera do dono ocupa a tela,
# miniatura quando ha tela compartilhada. As pecas sao igualadas num tamanho comum.
CHEIA = {"x": 0, "y": 0, "w": 1280, "h": 720}
vis = json.load(open(M["visibilidade"])) if M.get("visibilidade") else []
def fracao(a, b, estado):
    tot = sum(max(min(b, f["fim"]) - max(a, f["inicio"]), 0) for f in vis if f["estado"] == estado)
    return tot / max(b - a, 0.01)
regioes = [CHEIA if vis and fracao(a, b, "cheia") > 0.5 else r for a, b, _ in pecas]
comum = "scale=640:360," if any(g is CHEIA for g in regioes) and any(g is not CHEIA for g in regioes) else ""
if vis:
    sem = sum(fracao(a, b, "nao") * (b - a) for a, b, _ in pecas)
    print(f"camera: {sum(g is CHEIA for g in regioes)} pecas em quadro cheio, {sum(g is not CHEIA for g in regioes)} em miniatura; {sem:.0f}s sem nenhuma camera ligada")
# passo 1: cada peca e cortada em separado (leve em memoria), ja so com a area da camera de quem fala
import cv2, os, tempfile
pasta = tempfile.mkdtemp(prefix="montar_")
quadros, limites, lista = [], [0], []
for k, (a, b, _) in enumerate(pecas):
    d = b - a
    arq = os.path.join(pasta, f"p{k:03d}.mkv")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", video, "-an", "-sn", "-dn", "-map", "0:v:0",
                    "-vf", f"fps=30,crop={regioes[k]['w']}:{regioes[k]['h']}:{regioes[k]['x']}:{regioes[k]['y']}," + comum + "null",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "8", arq], check=True)
    antes = len(quadros)
    cap = cv2.VideoCapture(arq)
    while True:
        ok, q = cap.read()
        if not ok:
            break
        quadros.append(q)
    cap.release()
    limites.append(len(quadros))
    dq = (len(quadros) - antes) / 30            # o som da peca dura exatamente o que a imagem dura
    wav = os.path.join(pasta, f"p{k:03d}.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{dq + 0.5:.3f}", "-i", video, "-vn", "-sn", "-dn", "-map", "0:a:0",
                    "-af", f"apad,atrim=0:{dq:.4f},afade=t=in:d=0.03,afade=t=out:st={max(dq-0.04,0):.3f}:d=0.04",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", wav], check=True)
    lista.append(f"file '{wav}'")
open(os.path.join(pasta, "lista.txt"), "w").write("\n".join(lista))
tmp = os.path.join(pasta, "audio.wav")
subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(pasta, "lista.txt"),
                "-vn", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "pcm_s16le", tmp], check=True)

# passo 2: a camera preenche a tela inteira (9:16); a janela acompanha o rosto
import numpy as np
dur_audio = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", tmp],
                                 capture_output=True, text=True).stdout.strip() or 0)
print(f"conferencia de sincronia: imagem {len(quadros)/30:.2f}s, som {dur_audio:.2f}s")
h, w = quadros[0].shape[:2]
jw = int(round(h * 9 / 16)) // 2 * 2          # largura da janela 9:16
det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
cx = [None] * len(quadros)
for k in range(0, len(quadros), 3):
    fx = 540 / h
    g = cv2.cvtColor(cv2.resize(quadros[k], None, fx=fx, fy=fx, interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    f = det.detectMultiScale(g, 1.1, 5, minSize=(90, 90))
    if len(f):
        x, y, fw, fh = max(f, key=lambda z: z[2] * z[3])
        cx[k] = (x + fw / 2) / fx
achados = [c for c in cx if c is not None]
padrao = float(np.median(achados)) if achados else w / 2
centro, atual = [], padrao
for k in range(len(quadros)):
    if cx[k] is not None:
        alvo = cx[k]
        atual = alvo if k in limites else atual + (alvo - atual) * 0.18   # pan suave; salta nos cortes secos
    elif k in limites:
        prox = next((cx[j] for j in range(k, min(k + 15, len(quadros))) if cx[j] is not None), None)
        atual = prox if prox is not None else atual
    centro.append(atual)
centro = np.convolve(np.pad(centro, 7, mode="edge"), np.ones(15) / 15, mode="valid")
ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1080x1920",
                       "-r", "30", "-i", "-", "-i", tmp, "-map", "0:v", "-map", "1:a",
                       "-vf", "unsharp=5:5:0.6", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                       "-movflags", "+faststart", saida], stdin=subprocess.PIPE)
for q, c in zip(quadros, centro):
    x0 = int(min(max(c - jw / 2, 0), w - jw))
    ff.stdin.write(cv2.resize(q[:, x0:x0 + jw], (1080, 1920), interpolation=cv2.INTER_LANCZOS4).tobytes())
ff.stdin.close(); ff.wait()
import shutil
shutil.rmtree(pasta, ignore_errors=True)
print(f"rosto detectado em {len(achados)} de {len(range(0, len(quadros), 3))} quadros amostrados")
total = sum(b - a for a, b, _ in pecas)
print(f"ok: {len(pecas)} pecas, {total:.1f}s, limiar de silencio {limiar:.0f} dB")
for av in avisos:
    print("ATENCAO:", av)
def nivel(t):
    k = int((t - t0) * 100)
    return float(db[max(k - 3, 0):k + 3].mean())
for a, b, t in pecas:
    print(f"  {a:.2f}-{b:.2f} | volume no corte: entrada {nivel(a):.0f} dB, saida {nivel(b):.0f} dB | {t}")
