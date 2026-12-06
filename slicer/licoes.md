# Lições aprendidas

O robô lê este arquivo antes de cada rodada e acrescenta uma entrada no fim. O dono do canal pode editar à vontade.

## Do período de montagem (dezembro de 2026)

- Trecho contínuo de 30 segundos não é corte. O vídeo nasce de um gancho e conta uma ideia inteira, de 45 segundos a 2 minutos.
- Dois vídeos sobre o mesmo assunto, vindos da mesma conversa, deveriam ser um só.
- Tirar as falas dos colegas empobrece o vídeo. A interação fica.
- O robô não reprova vídeo por causa da imagem. Reprovação é do dono do canal.
- Os tempos de palavra da transcrição erram por frações de segundo: a tesoura segue o silêncio real do áudio.
- Gravações do Meet podem trazer uma faixa de legendas embutida, que travava o corte. O programa já a ignora.
- O nome na câmera não garante rosto na tela: a câmera pode estar desligada (só a foto de perfil) ou apontada para outro lugar.
- O Google pode criar uma segunda pasta "Google Meet" sem avisar. A gravação é procurada em todas.
- A transcrição do Gemini resolve quem fala e acha os assuntos; o tempo exato vem da transcrição própria.
- Reunião com a câmera ligada e conversa de verdade rende muito mais: 1h05 assim rendeu 15 vídeos.

## 06/12/2026 — reunião de 04/12/2026 17:02 (gqz-hdib-fvv), 1h06

- 15 vídeos propostos (7 + 8, dois caçadores), 15 entregues em "REUNIAO 2026-12-04 17h02". Rodada inteira: cerca de 56 minutos (transcrição 17 min, caçadores 3 min, montagem e envio 30 min).
- A transcrição própria (filtro de voz ligado) pula falas inteiras, sobretudo o áudio de VSL tocada na tela e falas sobrepostas. Três fragmentos, dois deles ganchos, ficaram com confiança abaixo de 0,6 e teriam saído do vídeo. Foram localizados à mão retranscrevendo só o trecho com `vad_filter=False`. Vale o alinhar.py fazer isso sozinho quando a confiança for baixa.
- Quando a visibilidade diz "nao" (câmera desligada), o vídeo sai com a tela preta: o montar.py recorta a miniatura mesmo vazia. "Como a gente matou o cara que lia o edital" saiu quase todo preto e "Eu olho pra você..." em boa parte. Entregues assim mesmo, como manda a regra, mas precisam de outro enquadramento (a tela compartilhada, por exemplo).
- Em trecho de VSL tocada na tela, o vídeo mostra a câmera de quem está na miniatura (um colega ouvindo), não a VSL.
- O montar.py tira as pausas: os vídeos saem de 10% a 25% mais curtos que a estimativa do caçador.
- notas_gemini.py deu erro 403 na primeira tentativa e funcionou na segunda, sem mudar nada. Repetir antes de desistir.
- `rclone cat` de arquivo que não existe responde "directory not found" (não é erro de pasta): é só a ausência da trava ou do processados.txt.
- Já existia na saída a pasta "REUNIAO 2026-12-04 17h (Carlo, Álvaro, Eduardo e Rodolpho)", do piloto, que parece ser a mesma reunião; como não havia processados.txt, ela foi processada de novo.
- Os dois caçadores acharam "êxodo profissional" em momentos diferentes da reunião (minuto 6 e minuto 35/60). Ficaram os dois vídeos, por serem conversas distintas.

## 06/12/2026 — melhorias feitas depois da primeira rodada

- Câmera desligada não dá mais tela preta: o montador procura um rosto no quadro inteiro (um colega com a câmera cheia, até na vertical) e, se não houver, mostra a tela compartilhada.
- Quando quem fala é a "Apresentação" (uma VSL tocando), o vídeo mostra a tela, não o colega que está ouvindo.
- Vídeo que mostra a tela compartilhada passa pela inspeção de senha e dado de cliente antes de ser entregue (passo 6b).
- A transcrição usa um filtro de voz mais suave, para não descartar fala com música de fundo.
