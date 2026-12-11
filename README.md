# Football Draft

Jogo multiplayer de leilão de jogadores e campeonato de futebol, desenvolvido com React, TypeScript, FastAPI, WebSocket e SQLite.

## Funcionalidades

- Salas para dois, três ou quatro participantes.
- Leilão em tempo real e montagem de equipes por posição.
- Catálogo de 170 atletas, com grupos Mundial e Brasileirão.
- Campeonato com semifinais, final, prorrogação e pênaltis.
- Campo 2D, narração, placar e estatísticas sincronizados.
- Administração privada do catálogo.

## Execução local

Requer Python, Node.js e as dependências de backend e frontend.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra o endereço exibido pelo Vite. Crie uma sala e compartilhe o código com os demais participantes.

## Documentação

- [Administração](ADMINISTRACAO.md)
- [Arquitetura da simulação](ARQUITETURA_SIMULACAO.md)
- [Implantação](PUBLICAR.md)
- [Fontes e referências](SOURCES.md)
- [Recursos fotográficos](FOTOS.md)

## Limitações

O futebol 2D é uma simulação simplificada, sem controle manual dos atletas. Notas e atributos do catálogo não representam dados oficiais de entidades esportivas. A persistência usa SQLite; ambientes com disco temporário podem perder dados após reinícios.

## Autoria e créditos

Criado por **Diego**. Fotos, marcas e recursos de terceiros permanecem vinculados a seus respectivos titulares; consulte as referências antes de redistribuir.
