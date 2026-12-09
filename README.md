# 🎬 Maratona: progresso dos vídeos direto no Explorer do Windows

Não tem janela de app. Você escolhe a pasta **uma vez** e, a partir daí, tudo acontece
no próprio Explorer:

* **Ícone sobre o vídeo:** 🟠 relógio = em andamento, 🟢 check = concluído.
* **Automático:** quando você dá play, o vídeo vira ⏳. Quando chega ao fim, vira ✅.
* **Tags** (coluna "Marcas"): `⬜ Não assistido`, `⏳ Em andamento`, `✅ Concluído`.
* **Clique direito → 🎬 Maratona** para marcar à mão, continuar ou ver o progresso.

## 📖 Para que serve (em 20 segundos)

Alguém baixou um curso com 60 aulas. Toda vez que abria a pasta, a mesma dúvida:
*"eu parei em qual?"* Assistiu à mesma aula três vezes e pulou outras sem perceber.

Aí instalou a **Maratona**. Deu play e apareceu um ⏳ no vídeo. Chegou ao fim e virou ✅,
sozinho. Agora essa pessoa abre a pasta e sabe na hora onde parou.

**Moral:** o app não te ensina nada, só não te deixa assistir a mesma aula três vezes. 🎬

> 🤖 **Este projeto foi criado inteiramente pelo Claude**, a IA da Anthropic, usando o
> [Claude Code](https://claude.com/claude-code). Veja [Créditos](#-créditos).

## ⬇️ Download

1. Vá em **[Releases](../../releases/latest)** e baixe `MaratonaVideos-windows.zip`.
2. Extraia o `.zip` em qualquer pasta.
3. Abra `MaratonaVideos\MaratonaVideos.exe`.

**Requisitos:** Windows 10 ou 11 (64 bits). Não precisa instalar Python nem mais nada,
porque o .NET Framework 4 usado pelos ícones já vem no Windows.

> O Windows SmartScreen pode avisar "o Windows protegeu o computador", porque o
> programa não é assinado digitalmente. Clique em **Mais informações → Executar assim mesmo**.

## Instalação: só abrir o .exe

1. Dê duplo clique em `MaratonaVideos.exe`, de qualquer pasta (Downloads, pendrive…).
   * Na primeira vez, ele **se instala sozinho** em
     `%LOCALAPPDATA%\Programs\MaratonaVideos` e se reabre de lá.
   * Cria o atalho **Maratona** no Menu Iniciar. Use esse atalho para adicionar outros cursos.
   * Depois disso, a pasta de onde você abriu pode ser apagada. Se ela tinha a DLL dos
     ícones em uso, apague depois de reiniciar o PC.
   * Abrir uma **versão nova** do `.exe` de outra pasta atualiza a instalação do mesmo jeito.
2. Escolha a pasta do curso ou série. O app vai:
   * colocar as Tags em todos os vídeos (subpastas incluídas);
   * criar o menu **🎬 Maratona** no clique direito;
   * iniciar o **vigia**, que também passa a iniciar com o Windows;
   * perguntar se você quer os **ícones sobrepostos**. Se aceitar, o Windows pede
     permissão de administrador **uma vez** e o Explorer reinicia (as janelas de pasta
     fecham e reabrem).
3. Para outro curso, abra **Maratona** no Menu Iniciar e escolha a outra pasta.

Toda vez que o app é aberto, ele confere e corrige sozinho o menu, o vigia, o início com o
Windows e os ícones. Nada precisa ser reconfigurado à mão.

> **Windows 11:** o menu fica em **"Mostrar mais opções"**
> (ou **Shift + clique direito**, ou **Shift+F10**).

## Como funciona a marcação automática

O vigia é um processo invisível, sem janela e sem ícone na bandeja. Ele lê os
**controles de mídia do Windows**, o mesmo painel que aparece quando você aperta as teclas
de volume. Players modernos publicam ali o título, a posição e a duração do que está tocando.

| Evento | Resultado |
|---|---|
| o vídeo começou a tocar | ⬜ vira ⏳ |
| chegou a 95% **ou** faltam menos de 20 s | vira ✅ |
| você fechou no meio | continua ⏳ |

* Funciona com o **Media Player do Windows** (testado), com Filmes e TV e com
  o VLC 3.0.12 ou mais novo.
* Funciona tanto com **duplo clique** quanto pelo menu "▶ Assistir".
* O vídeo é reconhecido pelo nome do arquivo. Se o mesmo nome existir em duas pastas
  (por exemplo "Aula 1" em cada módulo), o vigia descobre qual arquivo está aberto no player.
* **O ícone e a Tag aparecem 1 a 3 segundos depois que você fecha o player**, sem
  precisar apertar Atualizar. Enquanto o vídeo está aberto, o player trava o arquivo, e o
  Windows não deixa gravar a Tag nem o Explorer redesenhar aquele arquivo. O vigia
  confere a cada 2 s se o player já soltou o arquivo e então grava e avisa o Explorer.
* Registro do que o vigia fez: `%APPDATA%\MaratonaVideos\vigia.log`.

## Menu de clique direito

**Em um vídeo** → 🎬 Maratona:
`▶ Assistir` · `⏭ Concluir e assistir o próximo` · `⏳ Em andamento` · `✅ Concluído` ·
`⬜ Não assistido` · `✅ Concluir todos até este`. Funciona com vários vídeos selecionados.

**No fundo da pasta** → 🎬 Maratona:
`▶ Continuar maratona` · `📊 Ver progresso` (`12 / 45 vídeos concluídos - 26%`) ·
`🔄 Atualizar tags` (para vídeos novos).

## Detalhes

* **Limite de ícones do Windows:** o Windows mostra no máximo ~11 tipos de ícone
  sobreposto de programas, e o OneDrive usa 7. A Maratona usa 2 (não há ícone para ⬜) e
  fica na frente da fila. Se um dia instalar Dropbox, Google Drive e outros, algum
  pode deixar de aparecer.
* **Tags dentro do vídeo:** a tag é gravada nos metadados do arquivo (+~150 bytes). O
  vídeo em si e a data de modificação não mudam. Outras tags suas são mantidas.
* **Formatos:** `.mkv` e `.avi` não aceitam Tags no Windows, mas o **ícone funciona**.
* **Dados do app:** ficam em `%APPDATA%\MaratonaVideos`. Nada é criado na pasta dos vídeos.

### Desinstalar

```powershell
& "$env:LOCALAPPDATA\Programs\MaratonaVideos\MaratonaVideos.exe" desinstalar
```

Remove o menu, o vigia (e a inicialização com o Windows), os ícones, o atalho e a pasta
instalada. Para os ícones, o Windows pede permissão de administrador. As Tags dos vídeos
e o progresso salvo permanecem.

Outros comandos: `MaratonaVideos.exe icones` reinstala os ícones e
`MaratonaVideos.exe vigiar` inicia o vigia manualmente.

## Estrutura do projeto

```
projeto-app/
├── main.py                    # ponto de entrada
├── maratona/
│   ├── cli.py                 # comandos (escolher pasta, assistir, marcar, instalar...)
│   ├── core.py                # lógica de status de uma pasta (compartilhada)
│   ├── watcher.py             # vigia: detecta play/fim nos controles de mídia do Windows
│   ├── tags.py                # ler/gravar a propriedade "Marcas" (System.Keywords)
│   ├── overlay.py             # instala/remove os ícones sobrepostos (COM + HKLM)
│   ├── shell_menu.py          # menu "🎬 Maratona" + início automático (HKCU)
│   ├── state.py               # dados em %APPDATA% + trava entre processos + índice dos ícones
│   └── library.py             # varredura de pastas em ordem natural (Aula 2 < Aula 10)
├── overlay/
│   └── MaratonaOverlay.cs     # DLL dos ícones (C#, carregada pelo Explorer)
├── tools/
│   └── build_overlay.py       # desenha os .ico e compila a DLL com o csc.exe do Windows
├── requirements.txt           # pywin32, winrt (controles de mídia)
├── run.bat                    # executa a partir do código-fonte
└── build.bat                  # gera dist\MaratonaVideos\
```

## Gerar o executável

Dê duplo clique em **`build.bat`**. Ele instala as dependências, desenha os ícones,
compila a DLL com o `csc.exe` do .NET Framework (já vem no Windows) e gera
`dist\MaratonaVideos\`.

> Depois que os ícones estiverem instalados, o Explorer mantém a DLL aberta. Para
> atualizar uma instalação, rode `desinstalar`, reinicie o Explorer, substitua a pasta e
> execute de novo.

## 🤖 Créditos

Todo este projeto foi criado pelo **Claude** (modelo Claude Opus 5.5, da
[Anthropic](https://www.anthropic.com)) usando o [Claude Code](https://claude.com/claude-code),
a partir de pedidos em conversa com [Maximiano Andrade](https://github.com/Maximiano-Andrade),
que definiu o que o programa deveria fazer e testou no dia a dia.

O que o Claude fez:

* **Código:** todo o código-fonte em Python (`maratona/`), a DLL dos ícones em C#
  (`overlay/MaratonaOverlay.cs`), os scripts de build e os ícones ⏳ / ✅, desenhados
  por código em `tools/build_overlay.py`.
* **Diagnóstico:** encontrou e corrigiu os problemas, como o Media Player travando o
  arquivo e o ícone que só aparecia depois de apertar Atualizar.
* **Testes:** testou com cópias de vídeos reais, com capturas de tela do Explorer.
* **Documentação:** este README e as notas da versão.
* **Publicação:** criou o repositório, enviou o código e publicou a versão para download.
