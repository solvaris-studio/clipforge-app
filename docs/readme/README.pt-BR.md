<div align="center">

[English](../../README.md) · [עברית](README.he.md) · [Español](README.es.md) · **Português (Brasil)** · [Deutsch](README.de.md) · [Русский](README.ru.md) · [العربية](README.ar.md)

![ClipForge](../images/logo.svg)

# ClipForge

**Um estúdio de vídeo para clipes de jogos e vídeos de dados, que roda no seu próprio PC com Windows.**<br>
Edite, aplique sua marca e exporte Shorts, TikToks e vídeos do YouTube pelo navegador. Nada é enviado a lugar nenhum se você não pedir.

[![Baixar para Windows](https://img.shields.io/badge/Download_for_Windows-0e7490?style=for-the-badge)](https://github.com/solvaris-studio/clipforge-app/releases/latest)
[![Documentação (em inglês)](https://img.shields.io/badge/Documentation-334155?style=for-the-badge)](https://solvaris-studio.github.io/clipforge-app/)

[Instalar com o Scoop](#ou-com-o-scoop) · [Seu primeiro vídeo (em inglês)](../getting_started.md) · [Roteiro (em inglês)](../../ROADMAP.md)

[![Latest release](https://img.shields.io/github/v/release/solvaris-studio/clipforge-app)](https://github.com/solvaris-studio/clipforge-app/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/solvaris-studio/clipforge-app/total)](https://github.com/solvaris-studio/clipforge-app/releases)
[![CI](https://github.com/solvaris-studio/clipforge-app/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/solvaris-studio/clipforge-app/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

![O estúdio, um Short pronto com legendas e um vídeo de dados](../images/hero.webp)

</div>

_Traduzido com IA. [Correções são bem-vindas](../translating.md). As capturas de tela estão em inglês._

## Por que ClipForge

- **Primeiro no seu computador.** Seus clipes não saem do seu PC. O estúdio, os vídeos de dados e a tela de resultados não precisam de conta nem de chave.
- **Uma execução, todos os destinos.** As versões para Shorts, TikTok, Instagram e YouTube saem de uma única execução, cada uma no seu formato.
- **Rápido com placa de vídeo, e funciona sem ela.** A exportação usa o codificador da placa (NVIDIA, AMD ou Intel) quando existe uma, e a CPU quando não existe.
- **Nada para instalar.** Extraia o zip, clique duas vezes em `ClipForge.exe` e ele abre no navegador. Para remover, apague a pasta.
- **No seu idioma.** Inglês, hebraico, espanhol, português do Brasil, alemão, russo e árabe (os cinco últimos traduzidos com IA, [correções são bem-vindas](../translating.md)).
- **Gratuito e de código aberto.** Licença MIT.
- **Feito com ajuda de IA.** O ClipForge foi criado com a ajuda de IA e revisado pelo desenvolvedor.

## Seu primeiro vídeo

![Um clipe é carregado no estúdio, um estilo é escolhido, Executar, e o Short aparece nos resultados](../images/demo.gif)

1. Clique em **Estúdio** na barra lateral, depois em **Escolher pasta**, e escolha uma pasta com alguns clipes.
2. Em **Para onde vão os vídeos?**, marque Shorts, TikTok ou YouTube, e escolha um **Visual**.
3. Clique em **Executar**. Seus vídeos aparecem em **Resultados**.

O passo a passo completo, com capturas de tela, está em inglês: [Your first video in 5 minutes](../getting_started.md).

## O que ele faz

### Estúdio

Um editor de vídeo no navegador. O modo **Simples** leva você de uma pasta aos vídeos prontos em quatro passos, e **Normal** e **Avançado** abrem todas as configurações.

![Uma moldura com cantos arredondados, o nome do arquivo e legendas em várias linhas no player ao vivo](../images/branding.png)

No estúdio você pode:

- Cortar, converter para vertical com um enquadramento que acompanha a ação e adicionar camadas: texto, imagens, um logotipo ou marca d'água, uma moldura, o nome do arquivo.
- Adicionar legendas, destacar palavras nelas e normalizar o volume.
- Desfocar rostos, o chat e os nomes antes de compartilhar um clipe.
- Exportar para vários destinos (Shorts, TikTok, Instagram, YouTube, Twitch, Kick, Discord) em uma única execução, com um player ao vivo que mostra o resultado enquanto você edita.
- Mixar o microfone sobre o jogo em uma gravação com faixas separadas, e escolher os momentos de uma gravação longa que viram Shorts.
- Ter um projeto por pasta e salvar seu visual como estilo ou modelo.

### Shorts de uma gravação longa

Uma gravação longa vira vários Shorts, com zoom e câmera lenta no auge e uma facecam que acompanha seu rosto.

![De uma gravação longa a vários Shorts: a onda sonora e os momentos encontrados, cada um com uma imagem e uma pontuação](../images/shorts.png)

### Vídeos de dados

Transforme uma tabela em um vídeo com gráfico animado (corridas de barras, linhas, mapas de árvore, mapas) com títulos, narração e legendas.

![O editor de vídeos de dados](../images/dataviz.png)

### Gravação

Grave a tela, um jogo de PC ou um console com uma placa de captura. Mantenha um buffer de replay e salve os últimos momentos como clipe, ou controle o OBS na mesma tela.

![A tela de gravação: o buffer de replay, a gravação completa, a fonte, o microfone e a câmera, e a importação](../images/recording.png)

**Importação.** Traga clipes da NVIDIA, AMD, Xbox Game Bar, Steam, OBS e Elgato, e de um PlayStation, Xbox ou Switch.

### Publicação

Publicar em Resultados: YouTube, TikTok, Enviar para o Discord e um pacote de envio para Reels, Twitch e Kick.

![Um resultado selecionado com a publicação no YouTube e no TikTok, o envio para o Discord e o pacote de envio](../images/packages.png)

### Tela do celular

Veja o que está em execução, aprove clipes e execute de novo pelo celular.

![A tela do celular](../images/phone.png)

- **Resultados.** Todos os vídeos que você criou, em um só lugar, com player e ações rápidas.
- **Centro de notificações.** Execuções concluídas, falhas e tudo o que precisa de você.
- **Automação opcional.** Detecção de clipes, títulos e descrições com IA, envio ao YouTube, um bot do Discord, importação de clipes da Twitch e monitoramento dos replays do OBS. Cada uma fica desligada até você configurar (veja [Recursos opcionais](#recursos-opcionais)).

<details>
<summary><b>Mais capturas de tela</b></summary>

| | |
|---|---|
| ![A tela inicial: o que fazer, os últimos projetos, o que está em execução e o que está esperando](../images/home.png) | ![Modo simples: uma pasta, destinos, um visual e Executar](../images/simple.png) |
| A tela inicial: o que fazer, os últimos projetos, o que está em execução e o que está esperando | Modo simples: uma pasta, para onde vão os vídeos, um visual e Executar |
| ![O estúdio: a fila de clipes, o player ao vivo e a linha do tempo](../images/studio.png) | ![Um console com uma placa de captura, com o perfil do PlayStation 5](../images/recording_console.png) |
| O estúdio: a fila de clipes, o player ao vivo e a linha do tempo | Um console com uma placa de captura: PlayStation, Xbox ou Switch, cada um com seu perfil. A placa é medida primeiro, para a gravação usar o que ela realmente entrega |
| ![Resultados](../images/outputs.png) | ![O centro de notificações](../images/notifications.png) |
| Resultados | Centro de notificações |

![O codificador de vídeo nas configurações: o que foi encontrado neste computador e o que está em uso](../images/encoders.png)

O codificador segue a sua placa de vídeo: NVIDIA, AMD ou Intel.

</details>

## Instalação

1. Baixe o zip do ClipForge da [versão mais recente](https://github.com/solvaris-studio/clipforge-app/releases/latest).
2. Extraia em uma pasta à sua escolha, por exemplo `C:\ClipForge`.
3. Clique duas vezes em `ClipForge.exe`. O ClipForge abre no navegador.

Não há instalador e não é preciso ser administrador. Tudo fica nessa pasta, então remover o ClipForge é só apagá-la.

### Ou com o Scoop

Se você usa o [Scoop](https://scoop.sh):

```powershell
scoop bucket add clipforge https://github.com/solvaris-studio/scoop-clipforge
scoop install clipforge
```

Depois inicie o ClipForge pelo menu Iniciar. `scoop update clipforge` instala uma versão nova, e suas configurações e vídeos (`data` e `workspace`) são mantidos entre as atualizações.

### Requisitos

- Windows 10 ou 11, 64 bits.
- A placa de vídeo é opcional. Com uma placa NVIDIA, AMD ou Intel, a exportação usa o codificador dela e termina muito mais rápido. Sem uma, o ClipForge codifica na CPU.
- Espaço em disco para o aplicativo (cerca de 1 GB) e para seus vídeos.

## Recursos opcionais

O estúdio, o editor de vídeos de dados e a tela de resultados funcionam sem conta e sem chave. Cada recurso abaixo precisa de uma conta ou de uma chave sua. Sem eles, o ClipForge funciona do mesmo jeito, só sem aquele recurso.

| Recurso | Do que você precisa | Como configurar |
|---|---|---|
| Bot do Discord: aprovar clipes e executar tarefas pelo Discord | Um token de bot do Discord | `DISCORD_TOKEN` |
| Títulos, descrições e detecção de clipes com IA (Gemini) | Uma chave de API do Gemini | `GEMINI_API_KEY` |
| Envio ao YouTube e estatísticas do canal | Um cliente OAuth do tipo "Desktop app" para a YouTube Data API v3, do Google Cloud | Salve como `client_secret.json` na pasta do ClipForge. O primeiro envio pede para você fazer login. |
| Importação de clipes da Twitch | Um aplicativo da Twitch (ID e segredo do cliente) e o nome do seu canal | `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET`, `TWITCH_CHANNEL_NAME` |
| OBS: controle pela tela de gravação e monitoramento de replays | O OBS com o servidor WebSocket ligado (Tools, WebSocket Server Settings) | `OBS_WEBSOCKET_PORT` (padrão 4455) e `OBS_WEBSOCKET_PASSWORD`, se você definiu uma senha |
| Enviar para o Discord pela tela de resultados | O bot do Discord em execução, e `/clip_channel` no canal que você quiser | `DISCORD_TOKEN` |

As chaves ficam em um arquivo de texto chamado `.env` na pasta do ClipForge, uma por linha, por exemplo `GEMINI_API_KEY=sua-chave`. Adicione só as que você usa. A tela de diagnóstico 🩺 mostra quais chaves estão definidas e pode verificar se ainda funcionam.

## Privacidade

O ClipForge não exige conta e não tem análise de uso nem telemetria próprias.

**O que fica no seu PC**

- Vídeos, resultados, projetos e configurações: `workspace/` e `data/` na pasta do ClipForge (uma instalação pelo winget os guarda em `%LOCALAPPDATA%\ClipForge`), ou uma pasta de exportação que você escolher.
- Chaves e logins dos recursos opcionais: arquivos na pasta do ClipForge (`.env`, `client_secret.json`, `youtube_token.json`, `tiktok_cookies.txt`) ou o Gerenciador de Credenciais do Windows. O login do YouTube e os cookies do TikTok são criptografados para o seu usuário do Windows. O modelo de voz para texto fica no cache do Hugging Face na sua pasta de usuário.

**O que é enviado pela internet**

| Quando | Para quem | O quê |
|---|---|---|
| Sempre que o ClipForge abre | GitHub | Uma consulta ao número da versão mais recente |
| Legendas | Hugging Face | Um pedido do modelo de voz para texto: baixado na primeira vez e depois verificado se mudou. Seu áudio e seu vídeo não são enviados |
| Títulos com IA, avaliação de clipes e rascunhos de narração, com a sua chave do Gemini | Google | Quadros dos seus clipes, e texto |
| YouTube, TikTok ou Discord, depois de configurados | Esse serviço | Os vídeos que você publica ou envia, os dados deles e mensagens; do YouTube são lidas as estatísticas do canal |
| Importação da Twitch e monitoramento de Steam e RSS, depois de configurados | Twitch, Steam, os feeds que você adicionar | Suas chaves, o nome do canal ou os IDs da Steam e dos jogos, para buscar clipes e notícias |
| Vídeos de dados, quando você pede | Banco Mundial, OCDE, o órgão de estatística de Israel (CBS), flagcdn.com, GitHub ou um link que você colar | Um pedido para baixar dados, bandeiras ou mapas |

Cada serviço vê o seu endereço IP e trata o que recebe segundo os próprios termos; os links estão na [política de assinatura de código (em inglês)](../code_signing_policy.md#privacy).

**Seus arquivos de vídeo**

- A edição e a renderização acontecem no seu PC. Um vídeo só sai dele quando você o publica ou envia, ou em uma execução automática de publicação ou de compartilhamento que você configurou.
- As edições são salvas como arquivos novos. Algumas ferramentas movem originais: o cortador de histórias move a gravação que processou para `workspace/Processed_Gameplay`, e as ferramentas de aprovação, renomeação e limpeza movem ou renomeiam arquivos quando você as usa ou ativa (duplicados vão para a Lixeira).
- A tela do navegador é servida em `127.0.0.1` com um token de acesso que muda a cada início. Abrir pelo celular (rede local ou Tailscale) fica desligado até você ligar.

## Solução de problemas

<details>
<summary><b>"Windows protected your PC" (O Windows protegeu o computador) ao abrir <code>ClipForge.exe</code> ou <code>ClipForge.vbs</code>.</b></summary>

O ClipForge não é assinado com um certificado de assinatura de código, então o Windows SmartScreen avisa como faz com qualquer arquivo não assinado da internet. Clique em **More info** (Mais informações) e depois em **Run anyway** (Executar assim mesmo). Para evitar o aviso nos arquivos extraídos, clique com o botão direito no zip *antes* de extrair, escolha **Properties** (Propriedades), marque **Unblock** (Desbloquear) e clique em **OK**. Para conferir que o zip é o que foi publicado, compare o SHA-256 dele com as notas da versão ou com `SHA256SUMS.txt` na página da versão. No PowerShell: `Get-FileHash .\ClipForge-<version>-win64.zip`.

</details>

<details>
<summary><b>Abri <code>ClipForge.exe</code> e nada aconteceu.</b></summary>

Na versão 2.5.0 e anteriores, o primeiro início pode levar até um minuto sem mostrar nada, enquanto o Windows verifica os arquivos novos. Espere o navegador abrir em vez de iniciar de novo.

</details>

<details>
<summary><b>Meu antivírus bloqueia um arquivo ou o coloca em quarentena.</b></summary>

`ClipForge.exe` é um pequeno iniciador que abre o Python incluído (`launcher.pyw`) sem janela de console, e alguns antivírus marcam iniciadores assim por heurística. Confira o SHA-256 do zip como acima, restaure o arquivo e adicione a pasta do ClipForge como exceção. Os zips das versões são criados a partir do código deste repositório pelo GitHub Actions e trazem um atestado de compilação (`gh attestation verify`). `ClipForge.vbs` abre o ClipForge da mesma forma, sem o exe.

</details>

<details>
<summary><b>Não tenho uma placa de vídeo NVIDIA.</b></summary>

Você não precisa de uma. HEVC e AV1 também são codificados em placas AMD (AMF) e Intel (Quick Sync), e na CPU quando não há uma placa adequada; **Configurações gerais** mostra qual codificador foi encontrado e qual está em uso. Os perfis NVENC do publicador de Shorts passam para a placa que você tem. A saída H.264 do estúdio e o perfil padrão do publicador de Shorts (CPU Fallback, H.264) sempre usam a CPU.

</details>

<details>
<summary><b>A porta 8878 está em uso.</b></summary>

O ClipForge escuta em `127.0.0.1:8878`. Quando algo já responde nessa porta, `ClipForge.exe` supõe que o ClipForge está em execução e só abre o navegador; se outro programa usa a porta, você vê a página dele ou um erro em vez do ClipForge. Encontre-o com `netstat -ano | findstr :8878` (a última coluna é o ID do processo; o Gerenciador de Tarefas o mostra na guia Detalhes), feche-o e inicie o ClipForge de novo.

</details>

<details>
<summary><b>Onde ficam meus dados?</b></summary>

Na pasta do ClipForge, ao lado de `ClipForge.exe`: as configurações, o banco de dados e os logs em `data/`, e seus vídeos, resultados e projetos em `workspace/` (ou na pasta de exportação que você escolheu nas configurações). As chaves ficam em `.env`, na mesma pasta, e o login do YouTube em `client_secret.json` e `youtube_token.json`.

</details>

<details>
<summary><b>Como atualizo para uma versão nova?</b></summary>

O ClipForge avisa quando sai uma versão nova e traz o link da página dela. Pare o ClipForge (clique com o botão direito no ícone da bandeja e escolha **Stop server**), extraia o zip novo em uma pasta nova e copie para ela, da pasta antiga, `data/`, `workspace/`, `.env` e seus arquivos do YouTube (`client_secret.json`, `youtube_token.json`). (**Backup e restauração diários**, nas configurações, também guarda uma cópia das suas configurações e projetos.) Inicie o novo `ClipForge.exe` e apague a pasta antiga quando tudo estiver funcionando.

Para não precisar copiar da próxima vez, guarde seus dados fora da pasta do aplicativo: mova `data/` e `workspace/` para pastas à sua escolha e aponte para elas as variáveis de ambiente de usuário `CLIPFORGE_DATA_DIR` e `CLIPFORGE_WORKSPACE_DIR` (nas configurações do Windows, procure as variáveis de ambiente da sua conta). Depois disso, uma versão nova só precisa ser extraída.

</details>

<details>
<summary><b>Como desinstalo?</b></summary>

Pare o ClipForge (ícone da bandeja, **Stop server**) e apague a pasta dele. O ClipForge não instala mais nada, com duas exceções:
- Se você ligou o temporizador de despertar, desligue-o antes nas configurações ou apague a tarefa `ClipForge\WakeForNextTask` no Agendador de Tarefas.
- Se você configurou um webhook do Discord para os avisos dos vídeos de dados, ele fica salvo no Gerenciador de Credenciais do Windows (Credenciais do Windows, uma entrada que termina em `@RocketLauncher`).

</details>

## Code signing policy

As versões ainda não são assinadas. Como a assinatura vai funcionar, quem a aprova e o que o aplicativo envia pela rede: [Code signing policy (em inglês)](../code_signing_policy.md).

## Licença

O ClipForge é publicado sob a licença MIT; veja [LICENSE](../../LICENSE). Os componentes de terceiros, incluindo o ffmpeg que acompanha a versão, mantêm as próprias licenças, listadas nos avisos que vêm com ela.

## Para desenvolvedores

Executar a partir do código-fonte, os testes e a estrutura do código (em inglês): [docs/development.md](../development.md). O que está planejado: [ROADMAP.md](../../ROADMAP.md).

<!-- solvaris-links:start -->

---

<p align="center">
  <b>Criado pela Solvaris</b><br>
  <a href="https://solvaris-website.pages.dev/pt/projects/clipforge/">Página do projeto</a> · <a href="https://solvaris-website.pages.dev/pt/">Mais aplicativos, jogos e extensões</a>
</p>

<p align="center">
  <a href="https://www.youtube.com/@solvaris-studio"><img src="https://img.shields.io/badge/YouTube-FF0000?logo=youtube&amp;logoColor=white" alt="YouTube"></a>
  <a href="https://www.instagram.com/sol.varis/"><img src="https://img.shields.io/badge/Instagram-E4405F?logo=instagram&amp;logoColor=white" alt="Instagram"></a>
  <a href="https://www.tiktok.com/@solvaris1"><img src="https://img.shields.io/badge/TikTok-000000?logo=tiktok&amp;logoColor=white" alt="TikTok"></a>
</p>

<p align="center">
  Este projeto é gratuito. Se ele ajuda você, é possível apoiar o desenvolvimento:
</p>

<p align="center">
  <a href="https://ko-fi.com/solvaris1"><img src="https://img.shields.io/badge/Ko--fi-FF5E5B?logo=kofi&amp;logoColor=white" alt="Ko-fi"></a>
  <a href="https://buymeacoffee.com/solvaris"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&amp;logoColor=black" alt="Buy Me a Coffee"></a>
  <a href="https://www.patreon.com/c/Solvaris"><img src="https://img.shields.io/badge/Patreon-FF424D?logo=patreon&amp;logoColor=white" alt="Patreon"></a>
</p>

<!-- solvaris-links:end -->
