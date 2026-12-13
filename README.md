# Soccer Draft
### Monte o elenco no leilão. Escolha a tática. Dispute o campeonato.

Um jogo multiplayer de futebol em que a primeira disputa acontece antes do apito inicial: **cada lance decide quem vai jogar no seu time**. Depois do draft, acompanhe o campeonato em um campo 2D com placar e narração sincronizados.

![Leilão de jogadores do Soccer Draft](docs/images/leilao.png)
*Captura de demonstração: jogador disponível, posição, participantes e disputa de lances.*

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

## Executar localmente

Requer **Python e Node.js**. No PowerShell, inicie o backend:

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
