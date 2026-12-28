<!-- TEXTO PROPOSTO: por rever pelo Jaime antes de o repositório passar a público -->
# Voice Button

**English: [README.md](README.md)**

Um botão vermelho pequeno que fica no ecrã. Clicas, falas, clicas outra vez: o que disseste aparece escrito onde estava o cursor, em qualquer app. Um autocolante amarelo no canto guarda as tuas notas, escritas ou faladas.

É grátis, o código está todo aqui, e pode funcionar sem internet.

![Falar e ver o texto aparecer](docs/talk.gif)

## Instalar

| | |
|---|---|
| **Windows 10 ou 11** | [Descarrega Voice-Button-Setup.exe](https://github.com/DjimieSilva/voice-button/releases/latest/download/Voice-Button-Setup.exe) e abre-o |
| **Mac com chip Apple** | @@MAC_LINHA@@ |

A app não está assinada (custa dinheiro todos os anos), por isso o computador avisa da primeira vez:

- **Windows:** «O Windows protegeu o seu PC». Clica em **Mais informações** e em **Executar mesmo assim**.
- **Mac:** tenta abrir, depois vai a **Definições do Sistema, Privacidade e Segurança** e clica em **Abrir mesmo assim**.

## Da primeira vez

A app pergunta como é que a tua voz passa a texto:

- **Neste computador.** Grátis e privado, funciona sem internet. A app vê a máquina que tens e escolhe um modelo que ela aguente. Não precisa de placa gráfica.
- **Na internet, com a Groq.** Rápido em qualquer computador, mesmo antigo. A tua voz é enviada para a Groq. Precisa de uma conta grátis lá.

## Usar

| O quê | Como |
|---|---|
| Falar | Clica no botão vermelho, fala, clica outra vez |
| Menu | Passa por cima do botão e clica na seta |
| Notas | Passa por cima do autocolante amarelo. Escreve, ou clica em Speak |
| Lembretes | Passa por cima de uma nota e clica no relógio |
| Todas as notas | Clica em Board |
| Língua | Settings, «Language you speak». Em Auto, descobre sozinha |

## Os teus dados

- Está tudo numa só pasta, `Voice Button`, dentro da tua pasta de utilizador: notas em ficheiros `.md` normais, gravações, textos e definições.
- Com um modelo local, a tua voz nunca sai do computador.
- Sem conta e sem seguimento. A app só vai à internet para descarregar um modelo ou usar um serviço que escolheste.
- «Tidy new notes with AI» vem desligado. Se o ligares, as notas novas vão para a Groq para ganharem título e coluna.
- As chaves ficam no Gestor de Credenciais do Windows ou no Porta-chaves do Mac, nunca num ficheiro.

## O que foi testado

@@TESTADO@@

## Mudar a app

É Python simples. O mapa dos ficheiros está no [README em inglês](README.md#run-it-from-the-code). Licença [MIT](LICENSE): podes usar, mudar, partilhar e vender.

Feito por [Jaime Silva](https://jaimesilva.pt).
