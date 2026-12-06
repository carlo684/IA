#!/usr/bin/env python3
"""Monta, confere e entrega todos os videos propostos para uma reuniao.
Uso: produzir.py VIDEO palavras.json visibilidade.json alinhado.json PASTA_LOCAL "NOME DA PASTA NO DRIVE"
Para cada item de alinhado.json (saida de alinhar.py): monta o video (montar.py), transcreve o resultado para
conferencia, grava um .txt ao lado com titulo, texto do post, pontos de atencao e o que foi medido, e envia os
dois arquivos para a pasta do Drive (dentro de CORTES_PASTA_SAIDA, com a conta do robo).
Nenhum video e descartado: o que o robo observar vai anotado no .txt. Quem aprova ou reprova e o dono do canal."""
import json, os, re, subprocess, sys
video, palavras, vis_p, alin, local, destino = sys.argv[1:7]
aqui = os.path.dirname(os.path.abspath(__file__))
vis = json.load(open(vis_p))
V = json.load(open(alin, encoding="utf-8"))
V.sort(key=lambda v: -v.get("nota", 0))
os.makedirs(local, exist_ok=True)
def fr(a, b, es):
    return sum(max(min(b, f["fim"]) - max(a, f["inicio"]), 0) for f in vis if f["estado"] in es)
def roda(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
feitos, pendentes = 0, []
for n, v in enumerate(V, 1):
    nome = f"{n:02d} - " + re.sub(r'[\\/:*?"<>|—]', "", v["titulo"]).strip()[:70]
    bons = [f for f in v["fragmentos"] if f.get("inicio") is not None and f.get("fim") is not None
            and f["fim"] - f["inicio"] >= 2 and min(f["conf_inicio"], f["conf_fim"]) >= 0.6]
    fora = len(v["fragmentos"]) - len(bons)
    if not bons:
        print(nome, "| nenhum trecho localizado na gravacao; nao foi possivel montar", flush=True)
        continue
    tot = sum(f["fim"] - f["inicio"] for f in bons)
    rosto = sum(fr(f["inicio"], f["fim"], ("cheia", "mini", "outro")) for f in bons) / tot * 100
    dono = sum(fr(f["inicio"], f["fim"], ("cheia", "mini")) for f in bons) / tot * 100
    mj = os.path.join(local, "montagem.json")
    def frag(f):                                # audio de apresentacao (uma VSL tocando): mostra a tela, nao quem ouve
        d = {"inicio": f["inicio"], "fim": f["fim"]}
        if "apresenta" in str(f.get("quem", "")).lower():
            d["modo"] = "tela"
        return d
    json.dump({"fragmentos": [frag(f) for f in bons],
               "rosto": {"x": 962, "y": 270, "w": 318, "h": 180}, "visibilidade": vis_p, "pausa_max": 0.5}, open(mj, "w"))
    mp4 = os.path.join(local, nome + ".mp4")
    r = roda(["python3", os.path.join(aqui, "montar.py"), video, palavras, mj, mp4])
    if r.returncode:
        print(nome, "| ERRO na montagem:", r.stderr.strip()[-300:], flush=True)
        continue
    info = [l for l in r.stdout.splitlines() if not l.startswith("  ")]
    chk = os.path.join(local, "conferencia")
    roda(["python3", os.path.join(aqui, "transcrever.py"), mp4, chk])
    try:
        fala = " ".join(l.split("] ", 1)[1] for l in open(os.path.join(chk, "transcricao.txt"), encoding="utf-8").read().splitlines() if "] " in l)
    except Exception:
        fala = "(nao foi possivel transcrever o video pronto)"
    conf = min(min(f["conf_inicio"], f["conf_fim"]) for f in bons)
    open(os.path.join(local, nome + ".txt"), "w", encoding="utf-8").write(
        f"TITULO: {v['titulo']}\n\nGANCHO: {v['gancho']}\n\nIDEIA: {v.get('tese', '')}\n\nTEXTO DO POST:\n{v.get('legenda', '')}\n\n"
        f"NOTA DO GANCHO: {v.get('nota', '?')}/10\n\nPONTOS DE ATENCAO (decisao sua antes de publicar):\n{v.get('risco', '') or 'nenhum apontado'}\n\n"
        f"O QUE O ROBO MEDIU:\n" + "\n".join(info) +
        f"\ntempo com rosto na tela: {rosto:.0f}% (o dono do canal: {dono:.0f}%)"
        f"\nmenor confianca na localizacao dos trechos: {conf}"
        + (f"\n{fora} trecho(s) proposto(s) nao foram localizados com seguranca na gravacao e ficaram de fora" if fora else "")
        + f"\n\nO QUE SE OUVE NO VIDEO (transcricao automatica, pode ter erros):\n{fala}\n")
    if any("tela compartilhada" in l for l in info):
        # O video mostra a tela compartilhada em algum trecho: antes de entregar, passa pela inspecao de senha e dado
        # de cliente (agentes/inspetor.md). Guarda um quadro a cada 2 segundos e deixa a entrega para o tarjar.py.
        pq = os.path.join(local, "inspecao", f"{n:02d}")
        os.makedirs(pq, exist_ok=True)
        roda(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", mp4, "-vf", "fps=1/2,scale=540:960", "-q:v", "4", os.path.join(pq, "q_%03d.jpg")])
        pendentes.append({"numero": n, "video": mp4, "texto": os.path.join(local, nome + ".txt"), "quadros": pq, "destino": f"{destino}/{nome}"})
        print(nome, "|", " ; ".join(info), f"| rosto {rosto:.0f}% | AGUARDA INSPECAO DA TELA", flush=True)
        feitos += 1
        continue
    for ext in ("mp4", "txt"):
        roda(["rclone", "copyto", os.path.join(local, f"{nome}.{ext}"), "--drive-root-folder-id", os.environ["CORTES_PASTA_SAIDA"],
              f"robo:{destino}/{nome}.{ext}"])
    feitos += 1
    print(nome, "|", " ; ".join(info), f"| rosto {rosto:.0f}%", flush=True)
json.dump(pendentes, open(os.path.join(local, "inspecionar.json"), "w"), ensure_ascii=False, indent=1)
print(f"montados: {feitos} de {len(V)}; entregues: {feitos - len(pendentes)}; aguardando inspecao da tela: {len(pendentes)}")
