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
W, H = 1080, 1920
alt = int(W * r["h"] / r["w"]) // 2 * 2
fc = []
for k, (a, b, _) in enumerate(pecas):
    d = b - a
    fc.append(f"[0:v]trim={a-base:.3f}:{b-base:.3f},setpts=PTS-STARTPTS[v{k}];"
              f"[0:a]atrim={a-base:.3f}:{b-base:.3f},asetpts=PTS-STARTPTS,"
              f"afade=t=in:d=0.015,afade=t=out:st={max(d-0.02,0):.3f}:d=0.02[a{k}];")
n = len(pecas)
fc.append("".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac];")
fc.append(f"[vc]fps=30,crop={r['w']}:{r['h']}:{r['x']}:{r['y']},split[f1][f2];"
          f"[f1]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:6,eq=brightness=-0.25[bg];"
          f"[f2]scale={W}:{alt}:flags=lanczos,unsharp=5:5:0.8[fg];"
          f"[bg][fg]overlay=0:(H-h)/2,setsar=1[v];"
          f"[ac]loudnorm=I=-14:TP=-1.5:LRA=11[a]")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{base:.2f}", "-t", f"{span:.2f}", "-i", video,
                "-filter_complex", "".join(fc), "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", saida], check=True)
total = sum(b - a for a, b, _ in pecas)
print(f"ok: {n} pecas, {total:.1f}s")
for a, b, t in pecas:
    print(f"  {a:.2f}-{b:.2f} | {t}")
