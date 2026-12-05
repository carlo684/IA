#!/usr/bin/env python3
"""Monta um corte editado (versao 2). Uso: montar.py VIDEO palavras.json montagem.json SAIDA.mp4
montagem.json: {"fragmentos": [{"inicio": seg, "fim": seg}, ...]  (em qualquer ordem; a ordem da lista e a do video),
                "rosto": {"x","y","w","h"}  (area da camera de quem fala, em pixels do video original),
                "pausa_max": 0.35}
Cada fragmento e fatiado nas pausas maiores que pausa_max, que sao removidas (corte seco).
Saida: 1080x1920, 30 fps, H.264 + AAC, volume normalizado."""
import json, subprocess, sys

video, palavras_p, mont_p, saida = sys.argv[1:5]
P = json.load(open(palavras_p, encoding="utf-8"))
M = json.load(open(mont_p, encoding="utf-8"))
pmax = M.get("pausa_max", 0.35)

pecas = []
for fr in M["fragmentos"]:
    ws = [w for w in P if w["i"] >= fr["inicio"] - 0.03 and w["f"] <= fr["fim"] + 0.03]
    if not ws:
        continue
    grupo = [ws[0]]
    for w in ws[1:] + [None]:
        if w is not None and w["i"] - grupo[-1]["f"] <= pmax:
            grupo.append(w)
            continue
        a, b = P.index(grupo[0]), P.index(grupo[-1])
        folga_a = grupo[0]["i"] - (P[a - 1]["f"] if a else 0)
        folga_b = (P[b + 1]["i"] if b + 1 < len(P) else grupo[-1]["f"] + 9) - grupo[-1]["f"]
        ini = grupo[0]["i"] - min(0.12, max(folga_a, 0) * 0.5)
        fim = grupo[-1]["f"] + min(0.20, max(folga_b, 0) * 0.5)
        pecas.append((ini, fim, " ".join(x["t"] for x in grupo)))
        if w is not None:
            grupo = [w]

base = max(min(p[0] for p in pecas) - 3, 0)
span = max(p[1] for p in pecas) - base + 3
r = M["rosto"]
fc = []
for k, (a, b, _) in enumerate(pecas):
    d = b - a
    fc.append(f"[0:v]trim={a-base:.3f}:{b-base:.3f},setpts=PTS-STARTPTS[v{k}];"
              f"[0:a]atrim={a-base:.3f}:{b-base:.3f},asetpts=PTS-STARTPTS,"
              f"afade=t=in:d=0.015,afade=t=out:st={max(d-0.02,0):.3f}:d=0.02[a{k}];")
n = len(pecas)
fc.append("".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac];")
# passo 1: junta as pecas e recorta so a area da camera de quem fala
tmp = saida + ".tmp.mkv"
fc.append(f"[vc]fps=30,crop={r['w']}:{r['h']}:{r['x']}:{r['y']}[v];[ac]loudnorm=I=-14:TP=-1.5:LRA=11[a]")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{base:.2f}", "-t", f"{span:.2f}", "-i", video,
                "-filter_complex", "".join(fc), "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "8", "-c:a", "pcm_s16le", "-ar", "48000", tmp], check=True)

# passo 2: a camera preenche a tela inteira (9:16); a janela acompanha o rosto
import cv2, numpy as np
cap = cv2.VideoCapture(tmp)
quadros = []
while True:
    ok, q = cap.read()
    if not ok:
        break
    quadros.append(q)
cap.release()
h, w = quadros[0].shape[:2]
jw = int(round(h * 9 / 16)) // 2 * 2          # largura da janela 9:16
det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
limites, t = [0], 0.0                          # quadro em que comeca cada peca (corte seco)
for a_, b_, _ in pecas:
    t += b_ - a_
    limites.append(int(round(t * 30)))
cx = [None] * len(quadros)
for k in range(0, len(quadros), 3):
    g = cv2.cvtColor(cv2.resize(quadros[k], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    f = det.detectMultiScale(g, 1.1, 5, minSize=(90, 90))
    if len(f):
        x, y, fw, fh = max(f, key=lambda z: z[2] * z[3])
        cx[k] = (x + fw / 2) / 3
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
import os
os.remove(tmp)
print(f"rosto detectado em {len(achados)} de {len(range(0, len(quadros), 3))} quadros amostrados")
total = sum(b - a for a, b, _ in pecas)
print(f"ok: {n} pecas, {total:.1f}s")
for a, b, t in pecas:
    print(f"  {a:.2f}-{b:.2f} | {t}")
