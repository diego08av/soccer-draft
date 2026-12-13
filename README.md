# Soccer Draft
### Monte o elenco no leilão. Escolha a tática. Dispute o campeonato.

Um jogo multiplayer de futebol em que a primeira disputa acontece antes do apito inicial: **cada lance decide quem vai jogar no seu time**. Depois do draft, acompanhe o campeonato em um campo 2D com placar e narração sincronizados.

![Leilão de jogadores do Soccer Draft](docs/images/leilao.png)
*Captura de demonstração: jogador disponível, posição, participantes e disputa de lances.*

<details>
<summary>Navegar pelo README</summary>

- [Da sala ao troféu](#da-sala-ao-troféu)
- [O resultado aparece em campo](#o-resultado-aparece-em-campo)
- [Como uma sala evolui](#como-uma-sala-evolui)
- [Configure o tipo de disputa](#configure-o-tipo-de-disputa)
- [Entenda o draft](#entenda-o-draft)
- [Dos elencos ao campeonato](#dos-elencos-ao-campeonato)
- [Experimentar sozinho no computador](#experimentar-sozinho-no-computador)
- [Arquitetura e sincronização](#arquitetura-e-sincronização)
- [Verificações para desenvolvimento](#verificações-para-desenvolvimento)
- [Problemas comuns](#problemas-comuns)
- [Executar localmente](#executar-localmente)
- [Por trás do jogo](#por-trás-do-jogo)
- [Autoria e referências](#autoria-e-referências)

</details>

## Da sala ao troféu

1. **Crie a sala:** escolha o catálogo e a quantidade de participantes.
2. **Convide:** compartilhe o código para reunir o grupo no lobby.
3. **Dispute o leilão:** monte o time por posição, administrando o orçamento.
4. **Prepare a equipe:** escolha a tática antes do campeonato.
5. **Acompanhe os jogos:** veja o campo 2D, a narração, o placar e os resultados.

### Uma noite com quatro amigos

Escolham o catálogo completo e entrem na mesma sala. Na rodada de goleiros, decidam se vale disputar um nome forte ou guardar moedas para os atacantes. O elenco precisa funcionar como conjunto: vencer um leilão pode limitar suas escolhas nas próximas posições.

Quando todos estiverem prontos, o anfitrião inicia o campeonato. Com quatro participantes, o caminho passa por **semifinais e final**; empates podem levar à prorrogação e aos pênaltis.

## O resultado aparece em campo

![Campo 2D durante um gol na simulação](docs/images/campo.png)
*Captura de demonstração da simulação, com posições dos atletas e narração de um gol. As telas podem variar entre versões.*

| Recurso | Funcionamento |
| --- | --- |
| Salas | Dois, três ou quatro participantes; no formato de três, um bot completa a competição |
| Catálogos | Mundial, Brasileirão ou os dois grupos: 170 atletas ao todo |
| Draft | Disputa em tempo real, com montagem por posição |
| Campeonato | Formato ajustado ao número de participantes |
| Partidas | Simulação 2D com narração, estatísticas e placar sincronizados |

O campo é uma **simulação**, sem controle manual dos atletas. A montagem do elenco e a preparação da equipe são as decisões do jogador.

## Como uma sala evolui

```mermaid
flowchart LR
    A["Criar sala"] --> B["Lobby e configuração"]
    B --> C["Leilão por posições"]
    C --> D["Elencos e táticas"]
    D --> E["Campeonato"]
    E --> F["Campeão"]
```

O anfitrião configura a sala antes do draft. O início exige a quantidade de participantes prevista e os jogadores conectados. As ações de leilão são validadas no servidor.

## Configure o tipo de disputa

| Configuração | Opções disponíveis |
| --- | --- |
| Participantes humanos | 2, 3 ou 4 |
| Moedas iniciais | 30, 50, 75 ou 100 |
| Tempo de leilão | 10, 15, 20, 30 ou 45 segundos |
| Catálogo | Mundial, Brasileirão ou todos |
| Cartas por rodada | 2, 3, 4, 6, 8 ou 10, conforme o formato e a disponibilidade |
| Lance mínimo | 1, 2 ou 5 |
| Incremento do lance | 1, 2 ou 5 |
| Informação do atleta | Exibir ou ocultar o overall |
| Tática | Equilibrada, ofensiva, defensiva ou contra-ataque |
| Ritmo da narração | Lento, normal, rápido ou instantâneo |

Nem toda combinação é permitida: por exemplo, a quantidade de cartas precisa atender aos participantes e ao catálogo escolhido. O servidor confere essas condições ao aplicar as configurações.

O padrão definido no código usa **quatro participantes, 50 moedas e 15 segundos de leilão**. A captura acima demonstra outra configuração de sala.

## Entenda o draft

O elenco possui **cinco posições de escalação**:

```text
Rodada 1 → Goleiro
Rodada 2 → Defensor
Rodada 3 → Meio-campista
Rodada 4 → Atacante
Rodada 5 → Atacante
```

Os participantes disputam atletas para preencher essas posições. Quem investe demais cedo precisa lidar com menos moedas nas disputas seguintes. O preenchimento de posições pendentes depende das regras de reservas configuradas na sala.

### Exemplo de orçamento

Em uma sala com **50 moedas**, imagine que seu primeiro atleta custe **12**:

```text
Saldo inicial:           50
Compra do goleiro:      -12
Saldo após a compra:    38
Posições restantes:      4
```

As 38 moedas ainda precisam atender às próximas escolhas. Você pode buscar um time mais equilibrado ou concentrar recursos em alguns nomes; o leilão dos outros participantes influencia o que será possível.

Esse exemplo ilustra a decisão de orçamento. Não é uma recomendação de preço para um atleta específico.

## Dos elencos ao campeonato

Depois das cinco rodadas, revise o time e selecione a tática. O anfitrião inicia a competição quando as equipes estiverem completas.

| Participantes humanos | Composição | Caminho |
| --- | --- | --- |
| 2 | Duas equipes | Final direta |
| 3 | Três equipes humanas e um bot | Semifinais e final |
| 4 | Quatro equipes humanas | Semifinais e final |

A partida inclui eventos como passes, disputas, finalizações, faltas e gols. O campo e a narração apresentam a evolução da simulação. Prorrogação e disputa de pênaltis resolvem os empates conforme o andamento da competição.

**O overall não garante vitória.** A simulação inclui posições, escolhas táticas e eventos probabilísticos. Os atributos servem à experiência do jogo; não são uma previsão do futebol real.

## Experimentar sozinho no computador

Você pode conhecer o fluxo sem reunir um grupo:

1. Inicie backend e frontend com os comandos abaixo.
2. Abra o frontend e crie uma sala para dois participantes.
3. Use outra janela com armazenamento separado, como uma janela privada, para entrar com outro nome.
4. Confira que os dois participantes estão conectados.
5. Volte ao anfitrião para iniciar o draft.
6. Faça lances alternando entre as janelas e avance até os elencos.

Para convidar amigos em outros computadores, publique a aplicação ou configure um ambiente de rede adequado. `localhost` sempre aponta para o computador de quem abre o endereço.

## Arquitetura e sincronização

```mermaid
flowchart TD
    A["Navegador: React e TypeScript"] <-->|HTTP e WebSocket| B["FastAPI: sala e regras"]
    C["Outros participantes"] <-->|HTTP e WebSocket| B
    B --> D["Estado do draft"]
    B --> E["Campeonato e simulação"]
    B --> F["SQLite"]
```

O servidor mantém as regras da sala, o orçamento e a evolução da disputa. O cliente apresenta o estado recebido e envia as ações. Essa divisão evita que cada navegador decida sozinho quem venceu um lance.

| Pasta | Responsabilidade |
| --- | --- |
| `frontend/src/components/` | Cartas, sala, campo e campeonato |
| `frontend/src/hooks/` | Conexão e atualizações do draft |
| `frontend/src/simulation/` | Relógio e reprodução visual |
| `backend/app/game.py` | Regras do draft |
| `backend/app/tournament/` | Organização do campeonato |
| `backend/app/simulation/` | Motor e eventos das partidas |
| `backend/app/storage.py` | Persistência |
| `backend/tests/` e `frontend/tests/` | Verificações automatizadas |

## Verificações para desenvolvimento

Com as dependências instaladas:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests
```

Na pasta `frontend`:

```sh
npm test
npm run build
```

Os comandos permitem verificar regras e a compilação da interface. Executá-los localmente não equivale a validar uma implantação pública.

## Problemas comuns

| Sintoma | O que conferir |
| --- | --- |
| A interface abre, mas não cria sala | Backend ativo na porta 8000 |
| O anfitrião não consegue começar | Quantidade de participantes e estado de conexão |
| A segunda janela assume a mesma identidade | Use armazenamento separado para simular outra pessoa |
| Um amigo não abre o endereço enviado | Um endereço local não é uma implantação acessível pela internet |
| Configuração recusada | Compatibilidade entre participantes, cartas e catálogo |
| Dados desaparecem após reinício da hospedagem | Persistência do arquivo SQLite no ambiente de publicação |

## Executar localmente

Requer **Python e Node.js**. Obtenha o projeto:

```powershell
git clone https://github.com/diego08av/soccer-draft.git
cd soccer-draft
```

No PowerShell, inicie o backend:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Em outro terminal, na pasta do projeto:

```powershell
cd frontend
npm install
npm run dev
```

Abra o endereço exibido pelo Vite, normalmente **http://localhost:5173**. Para experimentar o fluxo local, abra outra janela e entre com o código da sala. Convites para pessoas fora do seu computador exigem uma implantação acessível pela rede; consulte o [guia de publicação](PUBLICAR.md).

## Por trás do jogo

**React · TypeScript · Tailwind CSS · FastAPI · WebSocket · SQLite**

O frontend apresenta a sala e as partidas; o backend coordena o estado compartilhado. A comunicação por WebSocket mantém os participantes atualizados durante o jogo.

- [Arquitetura da simulação](ARQUITETURA_SIMULACAO.md)
- [Administração do catálogo](ADMINISTRACAO.md)
- [Publicação](PUBLICAR.md)

## Autoria e referências

Criado por **Diego**. Notas e atributos são parte do jogo e não representam dados oficiais de entidades esportivas. A persistência usa SQLite; a hospedagem precisa preservar o disco para manter os dados entre reinícios.

Fotos, marcas e outros recursos mantêm os direitos de seus titulares. Consulte [fontes](SOURCES.md) e [recursos fotográficos](FOTOS.md).
