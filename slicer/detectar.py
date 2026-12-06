#!/usr/bin/env python3
"""Acha as gravacoes novas do Google Meet e controla o que ja foi processado.
Uso: detectar.py listar                 -> imprime em JSON as gravacoes pendentes (a mais antiga primeiro)
     detectar.py baixar ID ARQUIVO.mp4  -> baixa a gravacao
     detectar.py marcar ID "NOME"       -> registra a gravacao como processada
Le o Drive com a chave de leitura (remote "leitura", que enxerga qualquer pasta "Google Meet" do dono);
sem ela, usa o remote "robo" e as pastas CORTES_PASTA_GRAVACOES e CORTES_PASTA_GRAVACOES_2.
O controle fica em dois arquivos de texto na pasta _sistema do Drive (CORTES_PASTA_SAIDA):
  inicio.txt       data a partir da qual as gravacoes contam (so reunioes novas sao processadas)
  processados.txt  uma linha por gravacao ja processada: ID <tab> data <tab> nome"""
import datetime, json, os, re, subprocess, sys
SAIDA = os.environ["CORTES_PASTA_SAIDA"]
def rc(*a, raiz=None):
    cmd = ["rclone", *a] + (["--drive-root-folder-id", raiz] if raiz else [])
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout
leitura = bool(os.environ.get("RCLONE_CONFIG_LEITURA_TOKEN"))
REM = "leitura:" if leitura else "robo:"
def pastas():
    if leitura:
        _, o = rc("lsf", "--dirs-only", "--format", "ip", REM)
        return [l.split(";")[0] for l in o.splitlines() if l.split(";", 1)[1].rstrip("/") == "Google Meet"]
    return [os.environ[k] for k in ("CORTES_PASTA_GRAVACOES", "CORTES_PASTA_GRAVACOES_2") if os.environ.get(k)]
def texto(nome):
    c, o = rc("cat", f"robo:_sistema/{nome}", raiz=SAIDA)
    return o if c == 0 else ""
def grava(nome, conteudo):
    p = subprocess.run(["rclone", "rcat", f"robo:_sistema/{nome}", "--drive-root-folder-id", SAIDA], input=conteudo, text=True, capture_output=True)
    return p.returncode
def quando(nome):
    m = re.search(r"(\d{4})[-/／](\d\d)[-/／](\d\d) (\d\d):(\d\d)", nome)
    return f"{m[1]}/{m[2]}/{m[3]} {m[4]}:{m[5]}" if m else ""

acao = sys.argv[1]
if acao == "listar":
    inicio = texto("inicio.txt").strip()
    if not inicio:
        inicio = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        grava("inicio.txt", inicio + "\n")
    feitos = {l.split("\t")[0] for l in texto("processados.txt").splitlines() if l.strip()}
    agora = datetime.datetime.now(datetime.timezone.utc)
    pend = []
    for p in pastas():
        _, o = rc("lsf", "-R", "--files-only", "--format", "itsmp", "--separator", "\t", REM, raiz=p)
        for l in o.splitlines():
            i, t, s, m, caminho = l.split("\t", 4)
            if not m.startswith("video/") or int(s) < 20_000_000 or i in feitos or t < inicio:
                continue
            idade = (agora - datetime.datetime.strptime(t, "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)).total_seconds()
            if idade < 900:                     # chegou ha menos de 15 minutos: espera a proxima rodada
                continue
            nome = caminho.split("/")[-1]
            pend.append({"id": i, "nome": nome, "criado": t, "tamanho": int(s), "quando": quando(caminho), "pasta": p})
    pend.sort(key=lambda x: x["criado"])
    print(json.dumps({"conta": "leitura" if leitura else "robo", "pastas": len(pastas()), "inicio": inicio, "pendentes": pend}, ensure_ascii=False, indent=1))
elif acao == "baixar":
    alvo = sys.argv[3]
    tmp = os.path.dirname(os.path.abspath(alvo)) or "."
    c, o = rc("backend", "copyid", REM, sys.argv[2], tmp + "/")
    if c:
        print("falha ao baixar"); sys.exit(1)
    novo = max((os.path.join(tmp, f) for f in os.listdir(tmp)), key=os.path.getmtime)
    if os.path.abspath(novo) != os.path.abspath(alvo):
        os.replace(novo, alvo)
    print("ok:", os.path.getsize(alvo), "bytes")
elif acao == "marcar":
    linha = f"{sys.argv[2]}\t{datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M}\t{sys.argv[3]}\n"
    sys.exit(grava("processados.txt", texto("processados.txt") + linha))
