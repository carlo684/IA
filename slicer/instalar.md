# Instalar o slicer para uma pessoa nova

Este arquivo é para o Claude Code. Quando alguém abrir este repositório numa sessão na nuvem e pedir para instalar o slicer, siga os passos abaixo, um de cada vez, explicando em linguagem simples o que está acontecendo. A pessoa provavelmente não é técnica e pode estar no celular.

Estado deste instalador: escrito a partir de uma instalação real feita à mão, mas ainda não exercitado do começo ao fim com uma segunda pessoa. Se um passo não funcionar como descrito, diga isso à pessoa e adapte.

## O que a pessoa precisa ter

- Uma conta do Claude com Claude Code na nuvem.
- Uma conta Google em que as reuniões do Meet são gravadas, com as anotações do Gemini ligadas (são elas que dizem quem fala).
- Pelo menos uma reunião já gravada, com a câmera dela ligada.

## Passo 1: perguntar

- O nome dela exatamente como aparece no Google Meet.
- Sobre o que ela fala e para quem.
- O tom dos vídeos (com ou sem palavrão, mais agressivo ou mais profissional).

## Passo 2: criar o ambiente

Crie um ambiente pessoal só para o slicer (ferramenta de criar ambiente), com:

- rede limitada, gerenciadores de pacote permitidos, e os hosts `www.googleapis.com`, `oauth2.googleapis.com`, `huggingface.co` e `us.aws.cdn.hf.co`;
- variáveis não secretas: `RCLONE_CONFIG_ROBO_TYPE=drive`, `RCLONE_CONFIG_ROBO_SCOPE=drive.file`, `RCLONE_CONFIG_LEITURA_TYPE=drive`, `RCLONE_CONFIG_LEITURA_SCOPE=drive.readonly`;
- script de preparação: `apt-get update -qq`, `apt-get install -y -qq rclone`, `pip install -q faster-whisper "opencv-python-headless==4.10.0.84"`.

## Passo 3: autorizar o Google Drive, duas vezes

O robô usa duas chaves da mesma conta Google:

- **leitura** (`drive.readonly`): enxerga as gravações e as anotações do Gemini em qualquer pasta, mas não consegue alterar nem apagar nada;
- **robô** (`drive.file`): só consegue criar e mexer nos arquivos que ele mesmo criou, ou seja, a pasta de vídeos prontos.

Para cada chave:

1. Monte o link de autorização do rclone com o escopo certo e mande para a pessoa:
   `https://accounts.google.com/o/oauth2/auth?access_type=offline&client_id=202264815644.apps.googleusercontent.com&redirect_uri=http%3A%2F%2F127.0.0.1%3A53682%2F&response_type=code&prompt=consent&state=slicer&scope=` seguido de `https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fdrive.readonly` ou `https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fdrive.file`.
2. Ela abre, escolhe a conta e permite. A página seguinte dá erro (é esperado). Ela copia o endereço inteiro da barra e cola na conversa.
3. Troque o código do endereço pela chave, com `curl` em `https://oauth2.googleapis.com/token` (client_id acima; o client_secret sai de `rclone reveal eX8GpZTVx3vxMWVkuuBdDWmAUE6rGhTwVrvG9GhllYccSdj2-mvHVg`; `redirect_uri=http://127.0.0.1:53682/`; `grant_type=authorization_code`). Grave o resultado num arquivo, no formato do rclone: `{"access_token","token_type":"Bearer","refresh_token","expiry"}`. Nunca mostre a chave na conversa.
4. Teste a chave e envie o arquivo para a pessoa.
5. Ela abre o editor do ambiente, que é um campo de texto com uma linha `NOME=valor` por variável, e acrescenta uma linha: `RCLONE_CONFIG_LEITURA_TOKEN=` ou `RCLONE_CONFIG_ROBO_TOKEN=` seguido do conteúdo do arquivo. Quem cola a chave no ambiente é sempre a pessoa, nunca você.

Avise com clareza: as chaves ficam em texto puro na configuração do ambiente. A de leitura enxerga o Drive inteiro dela.

## Passo 4: montar a pasta do robô no Drive

Com a chave do robô:

1. Crie a pasta "Cortes prontos" na raiz do Drive e a subpasta `_sistema`.
2. Copie para `_sistema` os programas deste diretório (`*.py`), `rotina.md`, `licoes.md` (só o cabeçalho, sem as lições de outra pessoa) e a pasta `agentes`.
3. Preencha `regras-modelo.md` com as respostas do passo 1 e grave como `_sistema/regras.md`.
4. Proponha gravar no ambiente a variável `CORTES_PASTA_SAIDA` com o ID da pasta "Cortes prontos".

## Passo 5: ensinar o robô a reconhecer a pessoa na câmera

O `visibilidade.py` reconhece o dono do canal pelo rótulo com o nome que o Meet desenha na câmera.

1. Com a chave de leitura, baixe uma gravação recente dela.
2. Tire quadros de vários pontos e olhe: ache um segundo em que a câmera dela está em miniatura ao lado da tela compartilhada e outro em que está em quadro cheio.
3. Rode `python3 visibilidade.py --criar-modelos VIDEO T_MINI T_CHEIA modelos` e envie a pasta `modelos` para `_sistema/modelos`.
4. Rode o mapa nessa gravação e confira, por amostras, que os estados batem com a imagem.

Os recortes do rótulo no programa foram medidos em gravações 1280x720 do Meet. Se a gravação tiver outro tamanho ou o rótulo estiver em outro lugar, ajuste as coordenadas em `visibilidade.py` e diga à pessoa que fez isso.

## Passo 6: testar uma rodada

Siga `rotina.md` com a gravação baixada, do passo 3 em diante, e mostre os vídeos à pessoa. Registre o que ela aprovar e reprovar em `regras.md` e em `licoes.md`. Não ligue o agendamento antes de ela ver os vídeos de uma reunião e dizer que o formato está certo.

## Passo 7: ligar o agendamento

Crie uma tarefa agendada que abre uma sessão nova no ambiente do slicer a cada 2 horas, com notificação no celular, e com este texto:

> Você é o robô "slicer". Execute a rotina automática, sem pedir confirmação a ninguém. Comece com: `mkdir -p ~/slicer && cd ~/slicer && rclone copy --drive-root-folder-id "$CORTES_PASTA_SAIDA" robo:_sistema sistema`. Depois leia `~/slicer/sistema/rotina.md` por inteiro e siga cada passo. Se não houver gravação nova, responda só "Nenhuma gravação nova.". Nunca imprima variáveis cujo nome termina em TOKEN.

Diga à pessoa quanto do plano dela uma rodada consome (uma reunião de uma hora custou o equivalente a cerca de 7,60 dólares de processamento na instalação original) e como pausar a tarefa.

## O que dizer sempre

- As pessoas que aparecem nas reuniões precisam saber e concordar que as gravações viram conteúdo.
- O robô entrega os vídeos numa pasta. Ele não publica nada.
