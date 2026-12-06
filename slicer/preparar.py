#!/usr/bin/env python3
"""Prepara o texto do Gemini para os cacadores.
Uso: preparar.py NOTAS.txt visibilidade.json PASTA_SAIDA [MINUTOS_POR_PARTE]
Le as anotacoes do Gemini exportadas como texto (notas_gemini.py), separa os assuntos e a transcricao,
e grava em PASTA_SAIDA: parte1.txt, parte2.txt, ... (cada uma com os assuntos da reuniao e um trecho da
transcricao, com o que a camera mostra em cada bloco) e blocos.json (o horario de cada bloco)."""
import collections, json, os, re, sys
notas, vis_p, pasta = sys.argv[1], sys.argv[2], sys.argv[3]
por_parte = float(sys.argv[4]) * 60 if len(sys.argv) > 4 else 35 * 60
L = open(notas, encoding="utf-8").read().splitlines()
vis = json.load(open(vis_p))
os.makedirs(pasta, exist_ok=True)
hora = re.compile(r"^(\d\d):(\d\d):(\d\d)$")
i_tr = next((i for i, l in enumerate(L) if hora.match(l.strip())), len(L))
while i_tr > 0 and "Transcri" not in L[i_tr - 1] and i_tr - 1 > 0 and not L[i_tr - 1].strip():
    i_tr -= 1
i_det = next((i for i, l in enumerate(L[:i_tr]) if l.strip() == "Detalhes"), 0)
assuntos = "\n".join(l for l in L[i_det:i_tr] if l.strip() and "Transcri" not in l)
blocos, cur = [], None
for l in L[i_tr:]:
    m = hora.match(l.strip())
    if m:
        cur = {"t": int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]), "h": l.strip(), "linhas": []}
        blocos.append(cur)
    elif cur is not None and l.strip() and "transcrição foi encerrada" not in l and "gerada por computador" not in l:
        cur["linhas"].append(l.strip())
for i, b in enumerate(blocos):
    b["fim"] = blocos[i + 1]["t"] if i + 1 < len(blocos) else b["t"] + 60
def camera(a, b):
    c = collections.Counter()
    for f in vis:
        o = min(b, f["fim"]) - max(a, f["inicio"])
        if o > 0:
            c[f["estado"]] += o
    tot = sum(c.values()) or 1
    return " ".join(f"{k}:{round(v / tot * 100)}%" for k, v in c.most_common())
fim = blocos[-1]["fim"] if blocos else 0
n = max(1, round(fim / por_parte))
tam = fim / n if n else 0
for k in range(n):
    out = ["# Assuntos da reunião (anotações do Gemini, com o horário de cada um)\n", assuntos, "\n\n# Transcrição desta parte\n",
           "Cada bloco começa com o horário em que ele inicia e o que a câmera mostra nele: cheia = dono do canal em quadro cheio; "
           "mini = dono em miniatura; outro = colega na câmera; nao = nenhuma câmera com rosto.\n"]
    for b in blocos:
        if k * tam <= b["t"] < (k + 1) * tam or (k == n - 1 and b["t"] >= (k + 1) * tam):
            out.append(f"\n=== BLOCO {b['h']} (segundo {b['t']} a {b['fim']}) | câmera: {camera(b['t'], b['fim'])} ===")
            out += b["linhas"]
    open(os.path.join(pasta, f"parte{k + 1}.txt"), "w", encoding="utf-8").write("\n".join(out))
json.dump([{"t": b["t"], "h": b["h"], "fim": b["fim"]} for b in blocos], open(os.path.join(pasta, "blocos.json"), "w"))
quem = collections.Counter(l.split(":")[0] for b in blocos for l in b["linhas"] if ":" in l[:45])
print(f"ok: {len(blocos)} blocos, conversa ate {blocos[-1]['h'] if blocos else '-'}, {n} parte(s)")
print("quem fala:", ", ".join(f"{a} ({c})" for a, c in quem.most_common(6)))
