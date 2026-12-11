# Verificação · FOOTBALL DRAFT v0.2.0

Executada em 31/10/2026, Windows, Python 3.12.10 e Node.js 22.14.0.

- `python -m pytest -c backend/pytest.ini backend/tests -q`: **58 passaram**, em 4,13 s na última execução completa.
- Um aviso de depreciação de dependência: Starlette recomenda migrar de `httpx` para `httpx2` em seu TestClient. Não houve falhas. As versões verificadas estão em `backend/requirements.lock.txt`.
- `npm run build`: **sucesso**, incluindo `tsc -b` com modo estrito e Vite 6.4.5; 36 módulos transformados. Nenhuma dependência do jogo foi adicionada nesta atualização.
- Compilação sintática Python com `compileall`: sucesso.
- Os 16 testes anteriores continuam passando. Cobertura nova: configurações inválidas/host/bloqueio, mínimos e incrementos, reservas manuais por vaga, migração de salas antigas, importação de notas sem sobrescrita, backup SQLite, privacidade dos resultados, estatísticas e assistências, sementes, fadiga, táticas, prorrogação, pênaltis, reprodução, premiações e retomada do campeonato.
- Teste de força: 80 sementes com time de atributos 92 contra time de atributos 64; vantagem do forte e ocorrência de vitórias do inferior verificadas. Isso é uma barreira de regressão do protótipo, não calibração histórica profissional.
- Teste completo em Edge headless, com quatro contextos isolados, Playwright e banco de teste separado: criação/entrada, configurações sincronizadas, lance, draft completo, início do campeonato, partida ao vivo, recarga durante a simulação com preservação de identidade, mudança para velocidade instantânea, campeão igual nos clientes, quatro premiações e créditos com **Creator: Diegoat TN**. Resultado: **passou**, sem erros JavaScript de página.
- Viewports de desktop 1366×900 e celular 390×844. Tela móvel da partida verificada sem overflow horizontal. Capturas locais em `.tools/qa/screenshots/`: home, lobby, auction, teams, match, mobile-match e champion. A captura móvel foi inspecionada visualmente.
- O teste de navegador utilizou relógio acelerado somente em uma instância isolada nas portas 8011/5181. O código de produção não contém comandos para acelerar o servidor ou alterar resultados. Os serviços que o usuário abriu nas portas 8000/5173 não foram encerrados.
- Backup real consistente do SQLite original criado em `backups/draft-20261031T171855299216.db`, com verificação de integridade. Catálogos originais não foram regenerados. Testes usam bancos temporários e não apagam o banco existente.
- Fotografias: três arquivos Commons com licença e créditos revisados; API e downloads retornaram HTTP 403. **Zero fotos baixadas**; manifesto mantém disponibilidade falsa e interface usa o placeholder local. Não houve tentativa de contornar a restrição.
- Não foram feitos testes de carga extensivos, medição em celular físico, reprodução sonora em dispositivos reais nem publicação externa.

Python está em `.venv/`; Node/npm em `.tools/`. Playwright e Prettier foram instalados somente em `.tools/qa/`, sem modificar dependências do jogo. A documentação inclui comandos para o Node local e para instalações padrão do Windows. O README contém o procedimento de publicação com volume persistente e o mesmo SQLite.

## Preparação de hospedagem gratuita

- Verificação adicional: **66 testes passaram**, com um aviso de depreciação do TestClient, em 4,89 s. Inclui oito verificações novas das rotas de produção.
- Build do frontend repetido com sucesso após integrar a entrega pelo FastAPI.
- Dockerfile com build em duas etapas, execução sem root, um worker e porta configurável; `render.yaml` declara somente plano Free.
- Pacote de publicação preparado por allowlist, excluindo bancos, tokens de salas, ambientes e backups.
- Sem Docker instalado para construir a imagem localmente. Sem contas GitHub/Render conectadas para criar o serviço. **Nenhuma publicação externa ou URL pública foi gerada.**
- Limites do SQLite temporário no Render Free documentados em `PUBLICAR.md`. O banco local não é incluído no container ou no pacote.

## Administração privada de jogadores

- Última execução completa: **85 testes passaram**, em 32,08 s, com o mesmo aviso de depreciação do TestClient. Inclui os 66 anteriores e 19 testes administrativos.
- Verificados: administração desativada sem configuração, bloqueio para visitantes e anfitriões, senha errada, limite de tentativas, cookie HttpOnly/SameSite/seguro em produção, expiração, logout, cabeçalho anti-CSRF, notas inválidas, duplicações, revisões concorrentes, persistência, exportação sem credenciais e preservação do catálogo dos drafts em andamento.
- Catálogos JSON originais preservados. Overrides e histórico são gravados em tabelas adicionais do SQLite. O teste de persistência recarrega esses dados por uma nova instância do jogo.
- Build React/TypeScript passou, com 38 módulos transformados.
- Teste no Edge com credencial e banco isolados passou: login do proprietário, edição de overall/reflexos, manutenção de sessão e dados após recarga, cadastro de jogador, tela de 390×844 sem overflow, logout e HTTP 401 após encerrar acesso. Nenhum erro JavaScript de página.
- Capturas locais: `.tools/qa/screenshots/admin-desktop.png` e `admin-mobile.png`. Serviços isolados de teste encerrados após a verificação; serviços do usuário não foram encerrados.
- Nenhuma senha real foi configurada pelo agente: o proprietário deve executar `backend/scripts/setup_admin.py`. Configuração privada excluída do Git, Docker e pacote de publicação.
- Render Free continua sem persistência garantida para as edições online. A documentação explica a variável secreta de produção e o uso de exportações e backups.

## Salas para 2, 3 ou 4 pessoas

- Duas pessoas: dois times, nenhuma semifinal, uma final, campeão e premiações para dez atletas.
- Três pessoas: um bot inserido somente quando os três humanos estão conectados e o anfitrião inicia; quatro times e campeonato completo. O bot usa as regras autoritativas de saldo, incremento, vaga e prazo; tem um orçamento por carta baseado na qualidade visível e nas vagas restantes.
- Quatro pessoas: formato anterior preservado. Times de cinco atletas em todos os modos.
- Cartas por rodada: 2/3/4/6/8 no duelo e pelo menos 4 quando há quatro times, sempre limitado ao catálogo. Alterar de duelo para três/quatro pessoas ajusta automaticamente um limite de cartas insuficiente.
- Oito testes novos verificaram drafts e campeonatos completos nos três modos, limite de sala, ações do bot, orçamento, reconexão, reservas manuais, impossibilidade de assumir a identidade do bot e início com dois clientes WebSocket.
- Suíte completa: **94 testes passaram**, em 22,14 s, com um aviso de depreciação do TestClient. Build React/TypeScript concluído, com 38 módulos transformados.
- Teste no Edge com bancos e relógio isolados passou nos dois novos modos: lobby configurável, entrada com duas/três sessões humanas, draft completo, final direta ou semifinais/final com bot, mudança de velocidade, campeão igual em dois clientes e tela móvel sem overflow. Nenhum erro JavaScript de página. Capturas locais: `.tools/qa/screenshots/2-people-final.png` e `3-people-final.png`.

## Catálogo único de 170 jogadores e campo animado (validação histórica)

- Planilha do proprietário importada integralmente: 120 jogadores mundiais e 50 do Brasileirão. Comparação dos 170 registros com a planilha original passou. Os catálogos anteriores ficam somente em `backend/data/archives/`.
- Apenas o overall participa das habilidades da simulação. Atributos individuais ausentes ou alterados não mudam o resultado para a mesma semente.
- Quinze testes novos cobrem os três catálogos, os formatos de 2/3/4 pessoas, reservas do mesmo catálogo, isolamento de edições antigas, cadastro administrativo apenas com overall e projeção do campo.
- Suíte completa: **109 testes passaram**, em 26,45 s, com o aviso de depreciação já existente do TestClient.
- Edge automatizado: criação no modo Brasileirão, draft completo, dez atletas no campo, bola em movimento, reconexão, final e tela de 390×844 sem overflow. Nenhum erro JavaScript de página. Capturas: `.tools/qa/screenshots/pitch-desktop.png` e `pitch-mobile.png`.
- O campo representa os eventos reais da simulação; a movimentação entre eventos é uma ilustração simples, sem física independente ou alteração dos resultados.
- Backup do banco local anterior à importação: `backups/draft-20261031T190309326657.db`. Credenciais e banco não entram no pacote de publicação.

## Versão 0.3.0 — leilão e simulação contínua

- Arquitetura analisada antes da alteração: regras autoritativas em Game, bloqueio por sala compartilhado entre ticker e WebSocket, snapshots SQLite e frontend React. Detalhes em `ARQUITETURA_SIMULACAO.md`.
- Suíte completa: **119 testes Python passaram em 133,14 s**. Um teste adicional de passes simultâneos via dois WebSockets passou em 1,38 s: **120 testes Python verificados**. Permanece o aviso de depreciação do TestClient.
- Leilão: ID consumido na exposição mesmo sem comprador; restauração do histórico; passes encerrando imediatamente; lance líder atribuído uma única vez; ações e deadlines antigos sem efeito na carta nova; cartas e reservas inéditos nos formatos 2/3/4, inclusive com catálogo limitado do Brasileirão.
- Motor físico: determinismo por semente, limites de posição/velocidade/aceleração, bola sem saltos, goleiros e estados coletivos, gols por cruzamento da linha e estatísticas reduzidas dos acontecimentos. Atributos cadastrados afetam a simulação; valores ausentes são estimados e identificados. Messi usa a 10 e tem prioridade nas cobranças, com substituto se expulso.
- **Seis testes do replay passaram**: equivalência a 30/60/120 FPS, janelas incrementais, perda de janela, espera por rede sem acumular passo extra, alteração de velocidade/instantâneo e memória limitada.
- Build TypeScript/Vite passou, com 42 módulos. Edge automatizado passou em desktop e viewport móvel 390×844: draft, dez atletas, 120 amostras de animação com movimento entre atualizações da rede e sem saltos da bola, reconexão e final. Capturas locais em `.tools/qa/screenshots/pitch-desktop.png` e `pitch-mobile.png`.
- Administração no Edge passou com banco e credencial de teste isolados: edição de velocidade e aceleração, persistência conferida via API, formulário móvel sem overflow e logout. Nenhuma credencial real foi alterada. Nenhum erro JavaScript de página nos testes.
- O teste de vantagem usa equipes com diferença extrema de 28 pontos e permite domínio completo nessa amostra; outro teste com qualidades iguais verifica vencedores dos dois lados. Não se afirma calibração estatística contra futebol profissional.
- Salas antigas preservam resultados gravados. Campo e regras são simplificados; sem impedimento, substituições, lesões ou física vertical da bola. Não houve medição em celular físico nem teste extensivo de carga.

## Versão 0.3.1 — fluidez e posição preenchida

- Replay ao vivo com margem inicial de 350 ms para absorver jitter. Cronograma do servidor mantém deadlines ancorados, sem somar o atraso de cada ticker; atualizações atrasadas recuperam até quatro passos. A simulação e os resultados não mudam.
- Ao completar a posição em todos os times, a fila não exibida é descartada e o draft avança imediatamente. IDs ainda não exibidos continuam disponíveis. Cobrança e transição seguem sob o bloqueio da sala.
- **41 testes Python passaram**, abrangendo leilão, formatos 2/3/4, API/WebSocket, campeonatos, cadência e física. **Sete testes de replay passaram**, incluindo pacotes com atrasos alternados durante dez segundos, sem paradas após o buffer inicial. Build TypeScript/Vite passou.
- A margem acrescenta cerca de 350 ms à exibição inicial do campo. Interrupções de rede maiores ainda podem exigir recuperação; não houve medição em celular físico nesta correção.

## Versão 0.4.0 — segundos contínuos e IA por qualidade (histórico)

- Física aumentada de 20 para **60 Hz**, snapshots de 10 para **30 Hz** e reprodução por requestAnimationFrame com interpolação em passos de 1/60 s. IA mantém decisões a cada 200 ms, sem vincular decisões ao FPS.
- Relógio MM:SS calculado do tempo dos frames e compartilhado entre campo e placar. Modo normal escolhido pelo proprietário: aproximadamente três minutos por 90 minutos regulamentares, além de acréscimos e eventual prorrogação/disputa. O servidor informa a taxa de reprodução; lento/normal/rápido usam 4/2/1 segundos reais por minuto de jogo.
- IA local avalia qualidade técnica coletiva, espaço, corredores, receptores perigosos, pressão e cobertura. Domínio, passe, defesa e posicionamento influenciam o primeiro toque e as interceptações. Finalização influencia alcance e disposição para chutar; defensores que efetivamente cobrem a linha reduzem a oportunidade.
- Suíte completa: **127 testes Python passaram em 371,82 s**, com o aviso de depreciação já conhecido do TestClient. Inclui determinismo, estatísticas, física a 60 Hz, presença de todos os segundos gravados, preferência por finalizadores e redução de oportunidades pela defesa.
- **Oito testes de replay passaram**, incluindo exibição de todos os segundos no ritmo normal a 30/60/120 FPS, além dos testes de rede e memória anteriores. Build TypeScript/Vite passou, com 44 módulos.
- Em oito partidas comparativas com qualidades 88 e 72, o time de maior qualidade teve média de 56,8875% de posse e mais chutes. O teste automatizado usa seis sementes e verifica essa tendência. Isso é uma amostra de comportamento do protótipo, sem calibração com futebol profissional nem fixação de percentuais por partida.
- Edge em desktop e viewport móvel: 120 amostras de requestAnimationFrame com relógio contínuo sem saltos de segundos, dez atletas, bola em movimento sem saltos, reconexão, resultado instantâneo e ausência de erros JavaScript. A preparação dos times usou somente um endpoint do servidor de QA ignorado pelo Git; não existe esse endpoint na aplicação publicada. Capturas atualizadas em `.tools/qa/screenshots/pitch-desktop.png` e `pitch-mobile.png`.
- Uma tentativa com dois contextos em segundo plano registrou saltos e outra preparação por cliques expirou; a verificação final trouxe a página ao primeiro plano e isolou a preparação da partida. Dispositivos lentos, abas em segundo plano e perda prolongada de rede continuam sujeitos a recuperação, não a uma garantia universal de 60 FPS.

## Versão 0.5.0 — campo acelerado e fotos integradas

- Motor v3: seis segundos físicos por minuto lógico, em vez de dois. A duração física total é comprimida em 180 segundos no modo normal, incluindo prorrogação e disputa; atores, bola, eventos e relógio usam o mesmo fator. Física continua a 60 Hz; gravação tem um frame por segundo lógico e interpolação visual. O buffer inicial de 350 ms e o desempenho/rede podem acrescentar uma pequena margem na exibição.
- O mostrador apresenta o segundo intermediário quando um frame de tela é perdido, recuperando nos frames seguintes sem frear o campo. Busca explícita, resultado instantâneo e abertura de outro replay continuam permitindo salto deliberado.
- **48 testes do motor/catálogo/campeonato passaram em 664,45 s**, incluindo o guardrail de 80 partidas. Depois da alteração final de duração, **41 testes direcionados passaram em 43,93 s**, incluindo a prova de conclusão em 180 segundos simulados de reprodução. Não se somam esses números: há testes em comum.
- **Seis testes novos de fotos passaram**: associação por ID, idempotência, preservação dos originais/ratings, vínculo SHA-256 dos créditos, exclusão de imagem rejeitada, bloqueio de traversal e encerramento sem retries após 403/429. Fotos e arquivos de produção tiveram 14 testes direcionados passando após a correção MIME WebP.
- **Dez testes JavaScript passaram**, incluindo segundos intermediários após perda de frame, seeks, relógio acelerado, interpolação, rede e buffer limitado. Build TypeScript/Vite passou.
- TestClient na entrega de produção confirmou que as **99 URLs de fotos disponíveis retornam WebP real**, com HTTP 200 e Content-Type image/webp. M041 e M096 permanecem indisponíveis. O tipo MIME foi explicitado para funcionar também no Windows.
- Edge: cerca de 238 amostras em quatro segundos reais, relógio de 00:00 a 02:03 sem pular segundos na conferência final, campo acelerado contínuo, bola sem saltos, tela móvel sem overflow, reconexão e conclusão instantânea, sem erro JavaScript. Uma rodada anterior detectou saltos de segundos após frames de 33 ms; o mostrador intermediário corrigiu esse caso. Preparação de times usou somente o servidor isolado de QA.
- **99/170 fotos integradas; 71 ausentes**. Todos os 99 créditos estão pendentes de autor/licença: não foram apresentados como verificados. Originais e planilha de entrada preservados; cópia `football_draft_com_fotos_atualizado.xlsx` gerada. Cache e planilhas não entram na publicação. Wikipedia/Commons retornaram HTTP 403, impedindo concluir novas buscas neste ambiente.



## v0.5.1 ? continuidade e equil?brio (2026-11-03)

- Leil?o conserva o prazo original da carta em lances concorrentes; teste confirma fechamento e cobran?a no prazo.
- Prepara??o do campeonato executada em processo separado, sem disputar o GIL do servidor. Ticker ignora temporariamente salas bloqueadas; envio aos clientes em paralelo limita o impacto de conex?es lentas. Prepara??o ainda exige alguns segundos de c?lculo: bot?o informa andamento e impede cliques repetidos.
- Atualiza??o de 100 ms do rel?gio do leil?o desligada fora do leil?o, evitando renderizar toda a aplica??o durante as partidas.
- Buffer visual inicial de 1,25 s, compartilhado pelo campo e rel?gio; n?o h? espera por narra??o. Removida a faixa de gol sobre o campo. Teste de janelas de um segundo com at? 700 ms de oscila??o n?o apresentou congelamentos ap?s a prepara??o inicial. Interrup??es de rede maiores ainda podem exigir aguardar dados reais.
- Finaliza??es consideram erro por dist?ncia, ?ngulo e press?o; goleiros t?m maior capacidade de defesa. Oportunidades ruins s?o chutadas com menor frequ?ncia. Sem teto artificial de gols e sem alterar placares de partidas persistidas.
- Amostra local de oito sementes com times compar?veis: 3 a 5 gols, m?dia 4, contra 12, 15 e 16 gols nas tr?s sementes anteriores. Calibra??o do jogo, n?o valida??o estat?stica do futebol profissional.
- Verifica??o: 22 testes API/leil?o/simula??o existentes; 2 novas regress?es de prazo e distribui??o; 1 integra??o real de processo mantendo health responsivo; 15 testes de regras e campeonato; 14 de eventos/estat?sticas/prorroga??o/reprodutibilidade; 11 testes frontend. Build TypeScript/Vite aprovado. Teste de for?a de 80 jogos n?o repetido nesta vers?o.
- Criar uma nova sala ap?s o deploy para utilizar a nova calibra??o; campeonatos j? calculados mant?m resultados. Sem teste em aparelho f?sico ou garantia de FPS em qualquer dispositivo.


## v0.5.2 — overall oculto e desempenho (2026-11-12)

- Nova opção do anfitrião no lobby: ocultar overall nas cartas, times e dicas do campo (incluindo reprodução legada). Mantém notas internas e acesso administrativo. Validada como booleano, persistida e sincronizada; disponível também em salas antigas via defaults.
- Quadros imutáveis salvos uma vez em `room_replays`; `rooms` grava progresso com referências. Escritas atômicas, leitura compatível com snapshots antigos, limpeza de payloads sem referência e reutilização da final. Não altera o banco real durante os testes.
- Benchmark local de uma partida de 5.701 quadros: atualização de snapshot passou de aproximadamente 192 ms (snapshot completo) para 3,2 ms (progresso); estado periódico caiu de cerca de 4,7 MB para 188 KB. Medições ilustrativas em SQLite em memória, não promessa de latência de produção.
- Coeficientes de movimento calculados por minuto e descarte de contatos distantes antes da raiz quadrada; mantém timestep 1/60 e snapshots de 100 ms. Comparação final referência/otimizado na mesma semente: 3,797 s contra 3,177 s, resultado completo idêntico, incluindo todos os quadros. O cálculo de atributos usado pela IA permanece dinâmico.
- Preparação antecipada em processo separado quando todos os times estão completos. Fingerprint das escalações/táticas/configurações impede reutilizar cálculo antigo; alterações rápidas não criam um cálculo por clique. O início aguarda caso ainda não exista resultado válido. Mantém resultados privados antes da reprodução.
- 59 testes backend distintos aprovados em execuções complementares (configurações, regras, API, campeonato, simulação contínua e persistência), mais reforço final da integração de invalidação de tática. Uma falha inicial de cache de atributos foi corrigida limitando cache aos coeficientes físicos. 11 testes frontend aprovados. TypeScript/Vite build v0.5.2 aprovado.
- Edge headless em viewport 390×844: anfitrião ativa opção, convidado recebe alteração, ambos veem carta sem overall, convidado reconecta mantendo opção, sem overflow horizontal e sem erros JS. Screenshot local `.tools/qa/screenshots/hide-overall-mobile.png`.
- TestClient requereu acesso a sockets locais fora do sandbox Windows; temporários definidos no projeto para evitar permissões de diretórios antigos. Sem teste físico de celular ou carga de múltiplas salas. A preparação ainda pode demorar em hospedagem com CPU limitada, e quedas de rede maiores que o buffer podem interromper a imagem. Deploy Render não verificado pelo teste local.
