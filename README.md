# Spotify Mini para Linux

[![Versão](https://img.shields.io/github/v/release/shovelcheco2/herdr-spotify-mini-linux?label=vers%C3%A3o)](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/latest)
[![Plataforma](https://img.shields.io/badge/plataforma-Linux-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-Apache--2.0-green)](LICENSE)

[English](README.en.md)

Adaptação não oficial para Linux do [Spotify Mini](https://github.com/stefanoginella/herdr-powertools/blob/main/docs/spotify-mini.md) do [Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), de [Stefano Ginella](https://github.com/stefanoginella).

Controle o Spotify pela barra inferior do Herdr. Com a conta conectada, o mod acompanha o aparelho ativo pelo Spotify Connect, mesmo com o Spotify Desktop fechado. Sem login adicional, controla o aplicativo local pelo MPRIS.

Com Spotify Premium, você pode [conectar sua conta para buscar músicas, gerenciar a fila e trocar de dispositivo](#fila-opcional) dentro do Herdr.

![Painel com o progresso da faixa, volume e duas playlists fixadas](docs/janela.png)

- Ouça neste PC em segundo plano, sem navegador ou Spotify Desktop abertos
- Veja música, artista, álbum, capa e duração
- Reconheça as músicas e playlists pelas capas na Fila, na Busca, no Histórico, na Biblioteca e em Fixadas
- Pause, mude de faixa e ajuste o volume
- Fixe playlists com um nome à sua escolha
- Oculte o nome da faixa na barra ao compartilhar a tela

| Tocando | Em pausa |
| --- | --- |
| ![Barra com botão de pausa](docs/barra.png) | ![Barra com botão de reprodução](docs/pausa.png) |

## Instalação

Abra o Herdr pelo menos uma vez. Depois, no terminal, rode

```bash
curl -fsSL https://raw.githubusercontent.com/shovelcheco2/herdr-spotify-mini-linux/main/instalar.sh | bash
```

Para instalar uma versão específica, baixe o código-fonte em [Releases](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases), extraia o arquivo, entre na pasta e rode `./instalar.sh`. O script instala o mod em `~/.config/herdr-app/mods/spotify-mini` e adiciona atalhos livres a `keys.json`. Se você usa `HERDR_APP_HOME`, o instalador usa essa pasta. Não precisa de sudo.

Se a barra não aparecer, adicione o bloco `spotify-mini` de 32 px na parte inferior do seu layout pessoal no Herdr.

Para remover, rode `./instalar.sh --remover`. O instalador guarda uma cópia do mod em `data/spotify-mini` e preserva suas playlists. Caso o layout mantenha o espaço da barra, remova o bloco `spotify-mini` do layout.

### Requisitos

Testado no Ubuntu 26.04.1 com Herdr 0.1.21, Spotify Desktop, Python 3 do sistema, PyGObject e curl. Apenas o modo MPRIS requer o Spotify Desktop na mesma sessão gráfica do Herdr.

## Uso

Clique no equalizador ou no título para abrir o painel. A barra mostra os controles enquanto há uma faixa carregada, mesmo em pausa. Na paleta do Herdr, procure Spotify Mini para ocultar nomes na barra ou desativar os controles. Desativar o mod mantém a música tocando e preserva o espaço reservado pelo layout.

| Ação | No Herdr | No painel |
| --- | --- | --- |
| Abrir ou fechar | Ctrl + Alt + Shift + M | Esc fecha |
| Reproduzir ou pausar | Ctrl + Alt + Shift + P | Espaço |
| Faixa anterior ou próxima | Ctrl + Alt + Shift + ← ou → | ← ou → |
| Volume em passos de 10 pontos | Ctrl + Alt + Shift + ↓ ou ↑ | ↓ ou ↑ |
| Abrir opções para salvar | Ctrl + Alt + Shift + L | L |

### Playlists

Em **Fixadas**, use **Lista** ou **Grade**. A grade mostra cinco playlists por linha. Passe o mouse sobre a capa para ler o nome completo. O Herdr guarda a escolha entre sessões.

Clique em **+ Fixar**, informe um nome e cole o link ou a URI da playlist. Salvar o mesmo link atualiza o nome. Clique no nome para reproduzir a playlist. Use o botão direito para abrir a playlist no Spotify ou **−** para desafixar. Com a conta conectada, o clique esquerdo toca no aparelho ativo. No modo local, se o Spotify estiver fechado, o clique abre a playlist no aplicativo e pode ser necessário iniciar a reprodução lá.

No modo local, se o Spotify tomar o foco logo após o clique esquerdo, o mod minimiza a janela dele para voltar ao Herdr. O Spotify pode aparecer por um instante. Isso requer o Spotify em X11 ou XWayland e a biblioteca libwnck (`gir1.2-wnck-3.0` no Ubuntu). O clique direito continua abrindo a playlist normalmente.

### Reprodução e controle remoto

Com a conta conectada, inicie a música no celular, na TV ou em outro player compatível com Spotify Connect. O cabeçalho mostra o aparelho ativo. A barra, os atalhos e o painel acompanham a troca de aparelho em alguns segundos. Use **Dispositivos** para transferir a reprodução.

Clique ou arraste na barra de progresso para escolher um trecho da faixa. **Aleatório** alterna a ordem de reprodução. **Repetir** alterna entre repetir a lista, repetir a faixa e desligar. Os controles disponíveis dependem do aparelho. Sem conta conectada, o mod usa os recursos do cliente local.

### Tocar neste PC

**Compatibilidade da conta.** O Spotify impede a reprodução pelo librespot em algumas contas, mesmo com Premium. Se ocorrer o [erro de áudio documentado pelo projeto](https://github.com/librespot-org/librespot/issues/1649), o Mini encerra o receptor para impedir que ele pule músicas em sequência. O controle remoto de outros aparelhos continua disponível.

1. [Conecte a conta Premium](#fila-opcional) e abra **Dispositivos → Autorizar este PC**.
2. Na primeira vez, o Mini baixa o [spotifyd 0.4.2](https://github.com/Spotifyd/spotifyd/releases/tag/v0.4.2) e verifica o arquivo antes de instalar. Autorize o spotifyd no navegador com a mesma conta do Herdr. Confira as permissões solicitadas. Após a confirmação, feche a aba.
3. Clique em **Tocar neste PC**. O Mini inicia o receptor em segundo plano e solicita a transferência. Se não houver música em andamento, escolha uma faixa ou playlist no Herdr.

O receptor aparece no Spotify Connect como **Spotify Mini · nome do computador**. Fechar o painel mantém o áudio. **Encerrar** para o receptor e mantém a autorização. **Desvincular PC** também remove a credencial local do spotifyd. Para revogar a permissão no Spotify, use [Aplicativos da conta](https://www.spotify.com/account/apps/).

O [spotifyd](https://github.com/Spotifyd/spotifyd) é um cliente não oficial baseado no [librespot](https://github.com/librespot-org/librespot). O projeto librespot alerta que esse uso pode contrariar os termos do Spotify. A reprodução local é opcional e requer uma sessão de usuário com systemd e PulseAudio ou PipeWire com compatibilidade PulseAudio. Há pacotes para Linux x86_64, aarch64 e armv7l. A porta 8000 em 127.0.0.1 precisa estar livre durante o login.

Para baixar o receptor na instalação, execute `./instalar.sh --player`. A instalação comum só baixa o receptor ao escolher **Autorizar este PC**. Não há serviço habilitado na inicialização do computador.

### Recursos da conta

| Onde | O que você pode fazer |
| --- | --- |
| Dispositivos | Ver qual aparelho está ativo e transferir a reprodução pelo Spotify Connect |
| Buscar | Procurar músicas por nome ou artista e ver até 10 resultados |
| Histórico | Consultar até 50 faixas ouvidas recentemente |
| Biblioteca | Carregar suas playlists automaticamente, 50 por página, e usar **+ Fixar** para manter uma no painel local |
| Coração | Consultar a curtida da música atual, curtir ou remover a curtida |
| Botão **+** | Adicionar uma faixa da busca, do histórico ou da fila ao final da fila do dispositivo ativo |

**Fixadas** mantém os nomes e links salvos no computador. **Biblioteca** consulta as playlists da conta quando você abre a aba. Fixar e desafixar são ações locais. A busca dentro do painel é diferente do link **Buscar no Spotify**, que abre o aplicativo.

| Dispositivos | Biblioteca |
| --- | --- |
| ![Spotify Connect com notebook ativo e opção para transferir ao celular](docs/dispositivos.png) | ![Playlists da conta com opções de fixação](docs/biblioteca.png) |

| Busca no Herdr | Fila do dispositivo ativo |
| --- | --- |
| ![Resultados com artista, duração e botão para adicionar à fila](docs/busca.png) | ![Próximas músicas e botão Atualizar](docs/fila.png) |

### Fila opcional

Com a conta conectada, o painel abre na aba **Fila**. Sem conta, abre em **Fixadas**.

Para conectar sua conta, você precisa de Spotify Premium, navegador, cofre de senhas compatível com Secret Service e libsecret para Python (`gir1.2-secret-1` no Ubuntu). Cada pessoa configura seu próprio [app pessoal](https://developer.spotify.com/personal/documentation/web-api/concepts/access-tiers).

1. Abra o [painel de desenvolvedores do Spotify](https://developer.spotify.com/dashboard) e crie um app para a Web API.
2. Em **Redirect URIs**, cadastre exatamente `http://127.0.0.1:43821/callback` e salve.
3. Copie o **Client ID** do app. Guarde o **Client Secret** em particular. O mod só precisa do ID.
4. No Herdr, abra **Spotify Mini → Conta**, cole o ID e clique em **Conectar**. Autorize no navegador e volte ao Herdr em até três minutos.

Se você conectou a conta na versão 0.2.0, use **Conta → Desconectar** e conecte novamente para autorizar as novas permissões.

Inicie a reprodução no dispositivo desejado. A fila é consultada ao abrir a aba, ao clicar em **Atualizar** e após selecionar uma faixa. Quem já conectou a conta na versão 0.3.0 pode continuar com a mesma autorização.

**Na Fila, clique para avançar até a música escolhida.** O Mini salta direto para a posição no álbum ou na playlist quando confirma a sequência. Nos demais casos, inclusive com o aleatório ligado, silencia o aparelho, avança pela fila e restaura o volume. Isso pode levar alguns segundos. Se o aparelho não confirmar o silêncio, o Mini cancela o salto. A próxima faixa pode ser selecionada sem alterar o volume.

Em **Buscar** e **Histórico**, clicar em uma música inicia a faixa avulsa e pode substituir a sequência atual. Use **+** para adicioná-la à fila. Episódios, arquivos locais e itens indisponíveis aparecem apenas para consulta.

Para apagar o acesso salvo no computador, use **Conta → Desconectar** antes de remover o mod. Para revogar a autorização no Spotify, acesse [Aplicativos da conta](https://www.spotify.com/account/apps/). Se o acesso expirar, conecte novamente.

### Atalhos do Spotify

**Músicas curtidas** abre a coleção de faixas que você curtiu. Para ver suas playlists, selecione a janela do Spotify e pressione **Alt + Shift + 1**. Consulte os [atalhos do Spotify](https://support.spotify.com/us/article/keyboard-shortcuts/).

### Limitações

Sem conta conectada, use o coração para abrir a faixa no Spotify e salvá-la manualmente. Os links de busca e músicas curtidas dependem do suporte do cliente instalado a URIs do Spotify.

## Dados

Com a conta conectada, o mod consulta a reprodução periodicamente na Web API enquanto está ativo, mesmo com o painel fechado. Sem conta, lê a reprodução pelo D-Bus da sessão. O painel busca as capas nos servidores do Spotify. Ao abrir Fixadas com a conta conectada, o mod pode consultar a capa de cada playlist pelo identificador. A pasta `data/spotify-mini` do Herdr guarda até oito capas em `art` e cem miniaturas em `thumbs`. As playlists ficam em `shared.json` como nomes e identificadores, sem os parâmetros de compartilhamento. Os controles locais dispensam tokens.

A conexão usa OAuth com PKCE e solicita as seguintes [permissões do Spotify](https://developer.spotify.com/personal/documentation/web-api/concepts/scopes)

- `user-read-playback-state`, `user-modify-playback-state`
- `user-library-read`, `user-library-modify`
- `playlist-read-private`, `playlist-read-collaborative`
- `user-read-recently-played`

O Client ID e os tokens da Web API ficam no cofre do Linux. A fila fica na memória. O Herdr guarda a preferência entre lista e grade em `shared.json`.

O executável e a credencial do spotifyd ficam em `~/.local/share/herdr-spotify-mini` ou `$XDG_DATA_HOME/herdr-spotify-mini`. A credencial fica em `cache/oauth/credentials.json` com acesso restrito ao usuário. O Mini desativa a descoberta na rede local e o cache de áudio. Desconectar a conta ou desinstalar o mod também encerra o receptor e apaga a credencial local. O executável é distribuído pelo projeto spotifyd sob GPL-3.0 e baixado separadamente.

## Desenvolvimento

Rode `./testar.sh` na raiz para validar o mod sem instalar. O script executa as verificações sem abrir janelas na dock. Para consultar os dados que o Spotify fornece, use `/usr/bin/python3 player.py bar`. Após uma alteração, rode `./instalar.sh` para atualizar a cópia do Herdr e confira `herdr-app status`.

### Engrenagem na dock do GNOME

Ao executar `herdr-app check .` diretamente, pode aparecer por um instante uma engrenagem com o nome **Desconhecido** na dock. Várias verificações seguidas podem fazer o ícone piscar.

Desde a [versão 0.3.0](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/tag/v0.3.0), `./testar.sh` e `./instalar.sh` executam essas verificações sem abrir janelas. Para verificar o mod uma única vez, use

```bash
env -u DISPLAY -u WAYLAND_DISPLAY -u DESKTOP_STARTUP_ID -u XDG_ACTIVATION_TOKEN herdr-app check .
```

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

A interface e as funções seguem o [Spotify Mini do Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), de Stefano Ginella, distribuído sob [Apache 2.0](https://github.com/stefanoginella/herdr-powertools/blob/main/LICENSE). A integração Linux usa MPRIS e PyGObject. Os controles e ícones foram implementados para esta versão. Consulte [NOTICE](NOTICE).

As capturas mostram o mod rodando no Herdr com dados fictícios de MPRIS e Web API e o ícone de disco do próprio mod. Nenhuma capa ou gravação de terceiros foi usada.

Spotify é uma marca da Spotify AB. Este projeto é independente e não tem vínculo oficial com o Spotify ou o Herdr Power Tools.

## Licença

[Apache 2.0](LICENSE)
