# Spotify Mini para Linux

[![Versão](https://img.shields.io/github/v/release/shovelcheco2/herdr-spotify-mini-linux?label=vers%C3%A3o)](https://github.com/shovelcheco2/herdr-spotify-mini-linux/releases/latest)
[![Plataforma](https://img.shields.io/badge/plataforma-Linux-informational)](#requisitos)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-Apache--2.0-green)](LICENSE)

[English](README.en.md)

Adaptação não oficial para Linux do [Spotify Mini](https://github.com/stefanoginella/herdr-powertools/blob/main/docs/spotify-mini.md) do [Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), de [Stefano Ginella](https://github.com/stefanoginella).

Controle o Spotify Desktop pela barra inferior do Herdr. Esta implementação independente usa MPRIS e D-Bus no Linux. A versão original funciona no macOS.

![Painel com o progresso da faixa, volume e duas playlists fixadas](docs/janela.png)

- Veja música, artista, álbum, capa e duração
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

Testado no Ubuntu 26.04.1 com Herdr 0.1.21, Spotify Desktop, Python 3 do sistema, PyGObject e curl. O Spotify e o Herdr precisam estar na mesma sessão gráfica. O controle continua local quando você trabalha em um espaço remoto.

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

Clique em **+ Fixar**, informe um nome e cole o link ou a URI da playlist. Salvar o mesmo link atualiza o nome. Clique no nome para reproduzir a playlist. Use o botão direito para abrir a playlist no Spotify ou **−** para desafixar. Se o Spotify estiver fechado, o clique abre a playlist no aplicativo e pode ser necessário iniciar a reprodução lá.

Se o Spotify tomar o foco logo após o clique esquerdo, o mod minimiza a janela dele para voltar ao Herdr. O Spotify pode aparecer por um instante. Isso requer o Spotify em X11 ou XWayland e a biblioteca libwnck (`gir1.2-wnck-3.0` no Ubuntu). O clique direito continua abrindo a playlist normalmente.

### Atalhos do Spotify

**Músicas curtidas** abre a coleção de faixas que você curtiu. Para ver suas playlists, selecione a janela do Spotify e pressione **Alt + Shift + 1**. Consulte os [atalhos do Spotify](https://support.spotify.com/us/article/keyboard-shortcuts/).

### Limitações

O MPRIS não informa se uma música está curtida. O coração abre um menu para ir à faixa e salvar no Spotify. Os links de busca e músicas curtidas dependem do suporte do cliente instalado a URIs do Spotify.

## Dados

O mod lê a reprodução pelo D-Bus da sessão. Quando você abre o painel, pode buscar a capa em `i.scdn.co`. As oito capas mais recentes ficam em `data/spotify-mini/art` dentro da pasta do Herdr. As playlists ficam em `shared.json` como nomes e identificadores, sem os parâmetros de compartilhamento. O mod não pede senha ou token.

## Desenvolvimento

Valide o mod sem instalar com `herdr-app check .`. Rode `./testar.sh` na raiz. Para consultar os dados que o Spotify fornece, use `/usr/bin/python3 player.py bar`. Após uma alteração, rode `./instalar.sh` para atualizar a cópia do Herdr e confira `herdr-app status`.

## Créditos

Desenvolvido com auxílio de ferramentas de IA.

A interface e as funções seguem o [Spotify Mini do Herdr Power Tools](https://github.com/stefanoginella/herdr-powertools), de Stefano Ginella, distribuído sob [Apache 2.0](https://github.com/stefanoginella/herdr-powertools/blob/main/LICENSE). A integração Linux usa MPRIS e PyGObject. Os controles e ícones foram implementados para esta versão. Consulte [NOTICE](NOTICE).

As capturas mostram o mod rodando no Herdr com dados fictícios via MPRIS e o ícone de disco do próprio mod. Nenhuma capa ou gravação de terceiros foi usada.

Spotify é uma marca da Spotify AB. Este projeto é independente e não tem vínculo oficial com o Spotify ou o Herdr Power Tools.

## Licença

[Apache 2.0](LICENSE)
