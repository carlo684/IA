# Slicer

Transforma gravações de reunião do Google Meet em cortes verticais (formato Reels), usando o Claude Code.

Estado: piloto. Os dois programas abaixo já foram testados numa reunião real de 4h26; os agentes, o instalador e o agendamento ainda não estão neste repositório.

## Programas

- `transcrever.py VIDEO PASTA_SAIDA`: extrai o áudio com ffmpeg e transcreve com o faster-whisper (modelo `small`, no processador). Gera `transcricao.txt`, com o tempo de cada frase, e `palavras.json`, com o tempo de cada palavra.
- `cortar.py VIDEO cortes.json palavras.json PASTA_SAIDA`: gera um `.mp4` em 1080x1920, 30 fps, e um `.txt` por corte. Ajusta início e fim para o silêncio entre palavras, avisa quando um corte não começa ou não termina em fim de frase, aplica tarjas pretas e monta o enquadramento vertical. O formato do `cortes.json` está descrito no início do arquivo.

## Dependências

- ffmpeg
- Python 3 com `faster-whisper`
- rclone, para ler e gravar no Google Drive

## O que não fica aqui

O manifesto editorial, as lições aprendidas, os endereços das pastas do Drive e a chave de acesso são de cada pessoa e não entram no repositório.
