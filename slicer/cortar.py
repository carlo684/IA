#!/usr/bin/env python3
"""Gera os cortes. Uso: cortar.py VIDEO cortes.json palavras.json PASTA_SAIDA
cortes.json: lista de {"inicio": seg, "fim": seg, "titulo": str, "legenda": str,
  "tarjas": [{"x","y","w","h" em pixels do video, "inicio","fim" em segundos da reuniao}], "aviso": str,
  "recorte" | "tela" | "destaque": {"x","y","w","h"} em pixels do video original}.
A saida e sempre formato Reels: 1080x1920 (9:16), 30 fps, H.264 + AAC.
  recorte  = essa area preenche a tela toda (usar quando a camera de quem fala ocupa o quadro).
  tela     = so essa area do quadro vai no meio, sobre fundo desfocado (tira as bordas pretas).
  destaque = essa area (a camera de quem fala) aparece ampliada acima da tela.
As tarjas pretas escondem senha ou dado de cliente que apareca na tela.
Para cada corte grava NN - titulo.mp4 e .txt (titulo e texto do post). Nao gera legendas."""
import json, os, re, subprocess, sys

video, cortes_p, palavras_p, saida = sys.argv[1:5]
cortes = json.load(open(cortes_p, encoding="utf-8"))
palavras = json.load(open(palavras_p, encoding="utf-8"))
os.makedirs(saida, exist_ok=True)

def tempo(t):
    t = max(t, 0)
    return f"{int(t//3600):02d}:{int(t%3600//60):02d}:{int(t%60):02d},{int(round(t%1*1000))%1000:03d}"

for n, c in enumerate(cortes, 1):
    ini, fim = float(c["inicio"]), float(c["fim"])
    dentro = [w for w in palavras if w["i"] >= ini - 0.05 and w["f"] <= fim + 0.05]
    alerta = ""
    if dentro:  # o corte comeca e termina em silencio entre palavras, nunca no meio de uma
        a, b = palavras.index(dentro[0]), palavras.index(dentro[-1])
        antes = dentro[0]["i"] - (palavras[a - 1]["f"] if a > 0 else 0)
        depois = (palavras[b + 1]["i"] if b + 1 < len(palavras) else dentro[-1]["f"] + 9) - dentro[-1]["f"]
        ini = max(dentro[0]["i"] - min(0.20, max(antes, 0) * 0.6), 0)
        fim = dentro[-1]["f"] + min(0.45, max(depois, 0) * 0.6)
        if dentro[-1]["t"][-1:] not in ".!?":
            alerta += "O corte nao termina em fim de frase. "
        if a > 0 and palavras[a - 1]["t"][-1:] not in ".!?":
            alerta += "O corte nao comeca em inicio de frase. "
        if alerta:
            print("ATENCAO:", c["titulo"], "-", alerta)
    nome = f"{n:02d} - " + re.sub(r'[\\/:*?"<>|]', "", c["titulo"]).strip()[:80]
    base = os.path.join(saida, nome)
    def par(v):
        return int(v) // 2 * 2
    def rec(r):
        return f"crop={par(r['w'])}:{par(r['h'])}:{int(r['x'])}:{int(r['y'])}"
    tarjas = "".join(f"drawbox=x={t['x']}:y={t['y']}:w={t['w']}:h={t['h']}:color=black:t=fill:"
                     f"enable='between(t,{max(float(t.get('inicio', ini))-ini-0.5, 0):.2f},{float(t.get('fim', fim))-ini+0.5:.2f})',"
                     for t in c.get("tarjas", []))
    W, H = 1080, 1920  # formato Reels 9:16
    if c.get("recorte"):  # um pedaco do quadro (ex.: a camera de quem fala) preenche a tela inteira
        fc = (f"[0:v]{tarjas}{rec(c['recorte'])},scale={W}:{H}:force_original_aspect_ratio=increase,"
              f"crop={W}:{H},setsar=1[v]")
    else:  # quadro inteiro (ou so a area "tela") no meio, fundo desfocado, e opcionalmente o "destaque" em cima
        tela = rec(c["tela"]) + "," if c.get("tela") else ""
        d = c.get("destaque")
        fc = (f"[0:v]{tarjas}split={3 if d else 2}[a][b]{'[d0]' if d else ''};"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:4,eq=brightness=-0.2[bg];"
              f"[b]{tela}scale={W}:-2[fg];")
        if d:  # destaque em cima, tela embaixo, o conjunto centralizado na altura
            ld = 760
            hd = par(ld * d["h"] / d["w"])
            ht = par(W * (c["tela"]["h"] / c["tela"]["w"] if c.get("tela") else 9 / 16))
            topo = max((H - hd - 40 - ht) // 2, 60)
            fc += (f"[d0]{rec(d)},scale={ld}:{hd}[dd];[bg][dd]overlay=(W-w)/2:{topo}[t1];"
                   f"[t1][fg]overlay=(W-w)/2:{topo + hd + 40},setsar=1[v]")
        else:
            fc += "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{ini:.2f}", "-i", video,
                    "-t", f"{fim-ini:.2f}", "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
                    "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", base + ".mp4"], check=True)
    with open(base + ".txt", "w", encoding="utf-8") as f:
        f.write(f"TITULO: {c['titulo']}\n\nLEGENDA DO POST:\n{c.get('legenda','')}\n\n"
                f"TRECHO DA REUNIAO: {tempo(ini)[:8]} a {tempo(fim)[:8]}\n"
                + (f"TARJAS APLICADAS: {len(c['tarjas'])}\n" if c.get("tarjas") else "")
                + (f"\nAVISO PARA A REVISAO: {(c.get('aviso','') + ' ' + alerta).strip()}\n" if c.get("aviso") or alerta else ""))
    print("ok:", nome)
