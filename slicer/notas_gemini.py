#!/usr/bin/env python3
"""Baixa as "Anotacoes do Gemini" de uma reuniao (resumo + transcricao com o nome de quem fala).
Uso: notas_gemini.py "AAAA/MM/DD HH:MM" SAIDA.txt
Procura no Drive o documento cujo titulo contem "Anotacoes do Gemini" e a data e hora da reuniao,
e exporta como texto pela API do Drive. Usa a chave de leitura (RCLONE_CONFIG_LEITURA_TOKEN) ou,
na falta dela, a do robo (RCLONE_CONFIG_ROBO_TOKEN). Sai com codigo 2 se nao achar o documento."""
import json, os, subprocess, sys, urllib.parse, urllib.request
quando, saida = sys.argv[1], sys.argv[2]
bruto = os.environ.get("RCLONE_CONFIG_LEITURA_TOKEN") or os.environ["RCLONE_CONFIG_ROBO_TOKEN"]
tok = json.loads(bruto)
seg = subprocess.run(["rclone", "reveal", "eX8GpZTVx3vxMWVkuuBdDWmAUE6rGhTwVrvG9GhllYccSdj2-mvHVg"],
                     capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()
def post(url, dados):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, urllib.parse.urlencode(dados).encode()), timeout=60))
acesso = post("https://oauth2.googleapis.com/token", {"client_id": "202264815644.apps.googleusercontent.com",
              "client_secret": seg, "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"})["access_token"]
def get(url):
    import time
    for tentativa in range(4):                  # o Drive as vezes recusa a primeira chamada (403/429/5xx): tenta de novo
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + acesso}), timeout=120).read()
        except Exception as e:
            if tentativa == 3:
                raise
            time.sleep(5 * (tentativa + 1))
q = ("mimeType = 'application/vnd.google-apps.document' and trashed = false and name contains 'Gemini' and name contains '"
     + quando.replace("'", "") + "'")
r = json.loads(get("https://www.googleapis.com/drive/v3/files?" + urllib.parse.urlencode(
    {"q": q, "fields": "files(id,name,createdTime)", "pageSize": 10, "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"})))
if not r.get("files"):
    print("nao achei as anotacoes do Gemini para", quando); sys.exit(2)
f = r["files"][0]
txt = get(f"https://www.googleapis.com/drive/v3/files/{f['id']}/export?mimeType=text/plain").decode("utf-8", "replace")
open(saida, "w", encoding="utf-8").write(txt)
print(f"ok: {f['name']} ({len(txt)} caracteres)")
