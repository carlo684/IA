#!/usr/bin/env python3
"""Acha na gravacao o segundo exato de um trecho escolhido no texto do Gemini.
Uso: alinhar.py videos.json palavras.json blocos.json saida.json
Cada fragmento de videos.json traz bloco_inicio, bloco_fim (HH:MM:SS), comeca_com e termina_com (texto literal).
O programa procura essas palavras na transcricao precisa (palavras.json), perto do horario do bloco,
e grava inicio/fim em segundos e uma nota de confianca de 0 a 1 para cada ponta."""
import json, re, sys, unicodedata, difflib
videos, palavras_p, blocos_p, saida = sys.argv[1:5]
P = json.load(open(palavras_p, encoding="utf-8"))
B = json.load(open(blocos_p, encoding="utf-8"))
def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn")).split()
W = [(w["i"], w["f"], "".join(norm(w["t"]))) for w in P]
W = [w for w in W if w[2]]
def seg(h):
    a, b, c = h.split(":")
    return int(a) * 3600 + int(b) * 60 + int(c)
def fim_bloco(h):
    t = seg(h)
    return next((b["fim"] for b in B if b["t"] == t), t + 90)
def acha(texto, t0, t1, ponta):
    alvo = norm(texto)
    n = len(alvo)
    cand = [k for k, w in enumerate(W) if t0 - 20 <= w[0] <= t1 + 20]
    melhor = (0, None)
    for k in cand:
        for m in (n, n - 1, n + 1, n + 2):
            if m < 2 or k + m > len(W):
                continue
            r = difflib.SequenceMatcher(None, " ".join(alvo), " ".join(w[2] for w in W[k:k + m])).ratio()
            if r > melhor[0]:
                melhor = (r, (k, k + m - 1))
    if melhor[1] is None:
        return None, 0
    k0, k1 = melhor[1]
    return (W[k0][0] if ponta == "inicio" else W[k1][1]), round(melhor[0], 2)
V = json.load(open(videos, encoding="utf-8"))
for v in V:
    for f in v["fragmentos"]:
        t0, t1 = seg(f["bloco_inicio"]), fim_bloco(f["bloco_fim"])
        f["inicio"], f["conf_inicio"] = acha(f["comeca_com"], t0, fim_bloco(f["bloco_inicio"]), "inicio")
        f["fim"], f["conf_fim"] = acha(f["termina_com"], seg(f["bloco_fim"]), t1, "fim")
json.dump(V, open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for v in V:
    print(v["nota"], "|", v["titulo"])
    for f in v["fragmentos"]:
        d = (f["fim"] - f["inicio"]) if f["inicio"] is not None and f["fim"] is not None else -1
        print(f"   {f['inicio']} -> {f['fim']} ({d:.0f}s) confianca {f['conf_inicio']}/{f['conf_fim']} | {f['quem']}")
