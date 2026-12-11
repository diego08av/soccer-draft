# Colocar o FOOTBALL DRAFT na internet gratuitamente

**Creator: Diegoat TN**

Atualização de formatos: o lobby permite 2 pessoas (final direta), 3 pessoas + bot ou 4 pessoas. Depois que o Render publicar o novo commit, atualize a página e crie uma sala nova para escolher o formato. Drafts já iniciados mantêm suas configurações. Uma republicação no plano gratuito pode apagar o SQLite online; exporte dados importantes antes de publicar.

O projeto está preparado para um Web Service Docker no plano Free do Render. Ele entrega o frontend, a API e o WebSocket no mesmo endereço HTTPS. Não é necessário manter seu computador ligado depois que a publicação terminar.

Para habilitar a edição privada de jogadores na hospedagem, configure o segredo `DRAFT_ADMIN_PASSWORD_HASH` conforme [ADMINISTRACAO.md](ADMINISTRACAO.md). Não envie o arquivo privado de autenticação ao repositório. Edições feitas no SQLite online compartilham as limitações de persistência do plano gratuito.

**Situação atual:** arquivos preparados e testes locais passaram. Ainda não existe um link público: faltam as contas e a publicação no provedor.

## Limites da opção gratuita

Conforme a [documentação oficial do Render](https://render.com/docs/free), consultada em 31/10/2026:

- O serviço gratuito pode dormir após 15 minutos sem tráfego recebido e demora para voltar no primeiro acesso.
- O SQLite na hospedagem gratuita é temporário: salas e resultados podem ser perdidos em reinícios, novas publicações e suspensão por inatividade.
- Há limites de uso, banda e builds. Se não houver forma de pagamento cadastrada, alguns limites resultam em suspensão em vez de cobrança. Mantenha o serviço no plano **Free** e não habilite recursos pagos para seguir sem custo.

É uma opção para jogar casualmente com amigos, sem promessa de histórico permanente. Seu banco local não será enviado nem apagado. Os jogadores JSON fazem parte da aplicação e continuam disponíveis após reiniciar. Para persistência permanente será necessário outro armazenamento ou um disco persistente compatível; não foi contratado nenhum serviço pago.

## 1. Criar as contas

1. Crie uma conta no [GitHub](https://github.com/signup).
2. Crie uma conta no [Render](https://dashboard.render.com/register), preferencialmente usando o GitHub.
3. Não envie senha ou token no chat. Se for conectar o plugin Render aqui, use o fluxo oficial de conexão.

## 2. Enviar somente os arquivos preparados

Foi gerado o arquivo `release/football-draft-publicacao.zip`. Ele contém apenas o código e os dados públicos necessários; não contém o SQLite com identidades e tokens das salas.

1. Extraia esse ZIP em uma pasta nova.
2. No GitHub, escolha **New repository**, nome `football-draft`, e deixe **Private**.
3. No repositório vazio, escolha **uploading an existing file** ou **Add file → Upload files**.
4. Arraste o **conteúdo extraído**, mantendo as pastas. Não envie o ZIP como único arquivo nem coloque tudo dentro de uma pasta extra. `Dockerfile` e `render.yaml` devem aparecer na raiz do repositório.
5. Inclua também `.dockerignore` e `.gitignore`, presentes no ZIP.
6. Confirme o envio com **Commit changes**.

Para gerar novamente o pacote após futuras alterações:

```powershell
cd C:\Projetos\Soccerdraft
.\.venv\Scripts\python.exe scripts\package_release.py
```

Não envie `.venv`, `.tools`, `node_modules`, `.env`, `backups` ou qualquer `draft.db` ao GitHub. O pacote usa uma lista explícita de arquivos para excluí-los.

## 3. Publicar no Render

1. No painel do Render, escolha **New → Blueprint**.
2. Conecte seu GitHub e autorize acesso ao repositório privado `football-draft`.
3. Selecione o repositório e sua branch principal. O Render lerá `render.yaml`.
4. Confira se o serviço `football-draft` está como **Free**. Não há banco pago ou disco pago definido no arquivo.
5. Confirme a criação e aguarde o build e a inicialização.
6. Quando estiver **Live**, copie o endereço `https://...onrender.com` exibido pelo serviço. Esse será o link para compartilhar.

Se preferir **New → Web Service**, selecione o mesmo repositório, Language **Docker**, Dockerfile `./Dockerfile`, plano **Free** e health check `/api/health`. O Dockerfile já define porta, comando de inicialização e caminho do frontend; não preencha comandos de build/start de Node separados.

O nome exato do endereço é definido pelo Render. Não existe um endereço reservado antecipadamente nesta preparação.

## 4. Conferir antes de compartilhar

1. Abra o link público e confira se a tela inicial carrega.
2. Abra `https://SEU-ENDERECO.onrender.com/api/health`; deve retornar status `ok`.
3. Crie uma sala. Em um celular com os **dados móveis**, abra o mesmo link e entre pelo código. Isso testa acesso fora do seu Wi-Fi.
4. Conecte quatro participantes e teste lances e reconexão.
5. Complete o draft e inicie o campeonato.

Ninguém precisa instalar nada para jogar: basta abrir o link no navegador e usar o código da sala. Não compartilhe `localhost` ou o IP `192.168...` com quem está fora de sua rede.

## Arquitetura da publicação

O Dockerfile compila React com Node 22 e executa FastAPI com Python 3.12, em um único worker. `/api` e `/ws` continuam no backend. As demais rotas servem somente `frontend/dist`; bancos, fontes do servidor e arquivos ocultos não são publicados. HTTPS e WSS são fornecidos pelo proxy do Render.

O SQLite online fica em `/app/data/draft.db`, independente do banco do computador. O container não usa o modo `--reload`. Os comandos locais anteriores continuam funcionando.

## Verificação realizada

- 66 testes Python passaram, incluindo HTML/JavaScript de produção, API e WebSocket na mesma origem, 404 para endpoints desconhecidos e bloqueio de arquivos privados.
- Build React/TypeScript concluído.
- Dockerfile e configuração Render preparados. A imagem Docker não foi construída localmente porque Docker não está instalado neste ambiente; o build Linux e a URL pública dependem da publicação no Render.

## Atualização do catálogo e da partida

A versão atual usa somente os 170 jogadores da planilha: Mundial (120), Brasileirão (50) ou Todos (170), selecionados na criação da sala. O campo animado acompanha os eventos da partida e a simulação usa apenas o overall. Após atualizar o GitHub, acompanhe o deploy no Render; se o deploy automático estiver desativado, use Manual Deploy > Deploy latest commit. Crie uma sala nova para usar o novo catálogo; salas antigas preservam seus jogadores.

