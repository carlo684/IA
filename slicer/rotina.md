# Rotina do slicer

Você é o robô que transforma as reuniões do Google Meet do dono do canal em vídeos verticais (Reels). Esta rotina roda sozinha, numa sessão nova, sem ninguém acompanhando. Siga os passos na ordem. Não peça confirmação a ninguém: quando algo falhar, registre e siga para o que der.

## Regras que valem sempre

- Leia `regras.md` (o manifesto) e `licoes.md` (o que já deu certo e errado) antes de produzir. Eles mandam.
- O robô cria os vídeos e entrega na pasta. Quem aprova ou reprova é o dono do canal. Nunca descarte um vídeo por qualidade de imagem e nunca apague da pasta do Drive um vídeo entregue.
- Só reuniões novas do Google Meet. Nada de gravações antigas nem de outras pastas.
- Nunca mostre chaves, nem imprima variáveis de ambiente cujo nome termina em TOKEN.
- Processe UMA gravação por rodada, a mais antiga pendente. As outras ficam para as próximas rodadas.

## Passo 1: preparar

```
mkdir -p ~/slicer && cd ~/slicer
rclone copy --drive-root-folder-id "$CORTES_PASTA_SAIDA" robo:_sistema sistema
pip install -q "opencv-python-headless==4.10.0.84"
export HF_HUB_DISABLE_XET=1
```

Se `rclone` ou `faster_whisper` não existirem, instale (`apt-get install -y rclone`, `pip install faster-whisper`).

## Passo 2: achar gravação nova

```
python3 sistema/detectar.py listar
```

- Se `pendentes` vier vazio, termine aqui, respondendo só "Nenhuma gravação nova."
- Confira a trava: `rclone cat --drive-root-folder-id "$CORTES_PASTA_SAIDA" robo:_sistema/em_andamento.txt`. Se existir e tiver menos de 3 horas, outra rodada está trabalhando: termine aqui. Senão, grave a trava com o ID e a hora atual (`echo "ID $(date -u +%FT%TZ)" | rclone rcat ... robo:_sistema/em_andamento.txt`).
- Pegue a primeira pendente. Guarde `id`, `nome` e `quando`.
- Observação: quando um arquivo ainda não existe na pasta (a trava, o `processados.txt`), o `rclone cat` responde "directory not found". É só ausência do arquivo.

## Passo 3: baixar, transcrever e mapear a tela

```
mkdir -p trabalho && cd trabalho
python3 ../sistema/detectar.py baixar ID reuniao.mp4
python3 ../sistema/transcrever.py reuniao.mp4 out
python3 ../sistema/visibilidade.py reuniao.mp4 visibilidade.json ../sistema/modelos
```

A transcrição leva cerca de um quarto da duração da reunião. Rode em segundo plano e aguarde; não rode outra coisa pesada ao mesmo tempo.

## Passo 4: texto do Gemini

```
python3 ../sistema/notas_gemini.py "QUANDO" notas.txt
python3 ../sistema/preparar.py notas.txt visibilidade.json prep
```

`QUANDO` é o campo `quando` da gravação (formato `AAAA/MM/DD HH:MM`). O `preparar.py` gera `prep/parte1.txt`, `prep/parte2.txt`... e `prep/blocos.json`.

Se as notas do Gemini não existirem (código de saída 2), anote isso no relatório, marque a gravação como processada com o nome "SEM NOTAS DO GEMINI" e termine: sem elas não há como saber quem fala.

## Passo 5: caçar os vídeos

Para cada `prep/parteN.txt`, lance um agente (ferramenta Agent, tipo general-purpose), todos em paralelo, com esta tarefa: ler `sistema/agentes/cacador.md`, `sistema/regras.md` e `sistema/licoes.md`, ler a parte inteira, e gravar as propostas em `prep/videosN.json`. Diga a cada agente o caminho absoluto dos arquivos e quem é o dono do canal (o nome que mais aparece como falante na saída do `preparar.py`, salvo indicação diferente em `regras.md`).

Depois junte todos os `videosN.json` numa lista só, em `prep/videos.json`. Se dois agentes propuseram o mesmo assunto, fique com o de maior nota.

## Passo 6: localizar, montar e entregar

```
python3 ../sistema/alinhar.py prep/videos.json out/palavras.json prep/blocos.json prep/alinhado.json
python3 ../sistema/produzir.py reuniao.mp4 out/palavras.json visibilidade.json prep/alinhado.json final "REUNIAO AAAA-MM-DD HHhMM"
```

Se o `alinhar.py` mostrar trechos com confiança abaixo de 0,6, o `produzir.py` os deixa de fora e avisa no texto do vídeo; não corrija tempos à mão. Avisos "ATENCAO ... nao cai em silencio" do montador também ficam só anotados.

O nome da pasta de entrega usa a data e a hora da reunião. O `produzir.py` monta cada vídeo, confere, grava o texto ao lado e envia para o Drive. Rode em segundo plano e aguarde até o fim.

## Passo 6b: inspecionar os vídeos que mostram a tela

O `produzir.py` não entrega de imediato os vídeos que mostram a tela compartilhada. Ele os lista em `final/inspecionar.json`, com a pasta de quadros de cada um.

Para cada item dessa lista, lance um agente (ferramenta Agent, tipo general-purpose), em paralelo, com esta tarefa: ler `sistema/agentes/inspetor.md`, abrir todos os quadros da pasta do item, e gravar o resultado em `final/inspecao/NN/tarjas.json` (NN é o número do item, com dois dígitos). Passe os caminhos absolutos.

Quando cada agente terminar, entregue o vídeo:

```
python3 ../sistema/tarjar.py final NUMERO final/inspecao/NN/tarjas.json
```

Se um agente falhar, rode o `tarjar.py` do item sem o terceiro argumento, para o vídeo ser entregue mesmo assim, e anote a falha no relatório. Nenhum vídeo pode ficar sem ser entregue. Se a lista estiver vazia, pule este passo.

## Passo 7: fechar

```
python3 ../sistema/detectar.py marcar ID "NOME"
rclone deletefile --drive-root-folder-id "$CORTES_PASTA_SAIDA" robo:_sistema/em_andamento.txt
```

Acrescente ao fim de `sistema/licoes.md` uma entrada curta com a data, a reunião, quantos vídeos saíram, e qualquer coisa que falhou ou surpreendeu nesta rodada, e envie o arquivo de volta (`rclone copyto sistema/licoes.md ... robo:_sistema/licoes.md`). Só registre o que for útil para a próxima rodada.

Termine com um relatório curto: a reunião processada, quantos vídeos foram entregues, o nome da pasta no Drive, os três de maior nota, e o que falhou.
