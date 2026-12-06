# Slicer

Transforma as gravações de reunião do Google Meet em vídeos verticais (Reels), sozinho, usando o Claude Code.

Para cada reunião nova, o robô acha as ideias que rendem vídeo, monta cada uma num vídeo de 45 segundos a 2 minutos que abre no gancho, e entrega tudo numa pasta do Google Drive. Quem aprova ou reprova é o dono do canal.

## Como funciona

A rotina completa está em `rotina.md`. Em resumo:

1. `detectar.py` acha a gravação nova nas pastas "Google Meet" do Drive e controla o que já foi processado.
2. `transcrever.py` gera a transcrição com o tempo de cada palavra (faster-whisper).
3. `visibilidade.py` mapeia o que a câmera mostra: o dono em quadro cheio, em miniatura, um colega, ou nenhuma câmera com rosto.
4. `notas_gemini.py` baixa as anotações do Gemini da reunião, que trazem os assuntos e o nome de quem fala.
5. `preparar.py` divide esse texto em partes para os agentes caçadores (`agentes/cacador.md`), que propõem os vídeos.
6. `alinhar.py` localiza na gravação o segundo exato de cada trecho proposto.
7. `montar.py` monta cada vídeo: cortes só em silêncio real do áudio, pausas longas encurtadas, câmera em tela cheia seguindo o rosto, som e imagem com a mesma duração, 1080x1920.
8. `produzir.py` monta todos, confere, grava um texto ao lado de cada vídeo e envia para o Drive.

## O que é de cada pessoa e não fica neste repositório

- `regras.md`: o manifesto editorial do dono do canal.
- `modelos/`: duas imagens pequenas do nome do dono, como o Meet o desenha na câmera (`visibilidade.py --criar-modelos`).
- As chaves de acesso ao Drive e os endereços das pastas, que ficam nas variáveis do ambiente.

`licoes.md` começa com as lições da montagem do projeto e cresce a cada rodada.

## Dependências

ffmpeg, rclone, Python 3 com `faster-whisper` e `opencv-python-headless==4.10.0.84`.

## Estado

A rotina foi exercitada à mão em três reuniões reais. O instalador para novos usuários ainda não existe.
