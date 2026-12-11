# Leilão e futebol 2D — arquitetura

## Arquitetura encontrada e preservada

FastAPI mantém as salas, regras e moedas em `Game`, persiste snapshots no SQLite e publica o estado via WebSocket. Cada sala já tem um `asyncio.Lock`: comandos, reconexões e ticker usam o mesmo bloqueio. Não havia tarefas de cronômetro independentes por carta; o ticker compara o deadline da carta atual a cada 250 ms. React recebe snapshots e não decide compras ou resultados.

O motor anterior sorteava ações por minuto e `project_pitch` atribuía coordenadas depois. Isso produzia quadros ilustrativos, sem física responsável pelos resultados. Esse caminho permanece somente para visualizar partidas antigas gravadas.

## Correções do leilão

O ID entra em `used` ao exibir a carta, independentemente da compra. Reservas gratuitos também consomem IDs nunca mostrados. Ao carregar snapshots antigos, o histórico e a carta ativa recompõem a exposição. A seleção e a fila filtram IDs usados.

`close_card(room, auction_id)` verifica fase e ID antes de cobrar ou atribuir o atleta. Cartas antigas não podem ser fechadas novamente. Quando todos os concorrentes ainda sem vaga passam, a carta termina dentro do mesmo bloqueio da sala. O líder não precisa passar: seu lance continua válido. O deadline antigo deixa de ser consultado quando a carta é substituída. O estado resultante é persistido e transmitido aos clientes.

As cartas configuradas são o máximo de ofertas por rodada. O servidor reduz esse número para preservar atletas inéditos suficientes para todas as vagas restantes, incluindo o segundo atacante. Isso evita esgotar a base de 50 jogadores do Brasileirão quando ninguém compra.

## Simulação autoritativa contínua

`continuous.py` integra posições e velocidades a cada **1/60 s (60 Hz)**, com decisões a cada 200 ms. O motor v3 simula seis segundos físicos por minuto lógico e grava um frame a cada 100 ms físicos, isto é, um frame por segundo do relógio de jogo. A reprodução normal usa a duração física total dividida por 180: campo, bola, relógio e eventos percorrem a mesma linha do tempo em três minutos reais, inclusive se houver prorrogação e pênaltis. Isso acelera também os lances, que antes usavam velocidade física normal. O servidor calcula e grava a partida com uma semente. O cálculo inicial é executado em um processo separado, mantendo o event loop de rede livre; a aplicação do resultado e a persistência ocorrem na thread principal sob o bloqueio da sala. A final de quatro times é preparada no mesmo cálculo e permanece privada até a sua vez.

Cada atleta tem posição, velocidade, direção, alvo, cooldown e estado. Steering com chegada, separação e aceleração limitada controla o deslocamento; limites do campo restringem a velocidade antes da integração. Contatos próximos alimentam disputas, dribles, desarmes e faltas. A bola tem posição e velocidade independentes, atrito e trajetória contínua. Contatos usam a distância ao segmento percorrido no passo, reduzindo o risco de atravessar atletas entre dois frames. Gols exigem cruzar a linha de fundo entre as traves; não são sorteados por um gerador separado de placar.

A IA utiliza POSITIONING, SUPPORTING, PRESSING, MARKING, DRIBBLING, PASSING, SHOOTING, INTERCEPTING e RECOVERING, além do estado disponível IDLE. Uma formação GK–DEF–MID–FWD–FWD orienta a ocupação. Um jogador de linha pressiona; os demais oferecem cobertura ou apoio. Utilidade dos passes considera avanço, distância, pressão, corredor e espaço do receptor. Condução desvia do marcador. Táticas alteram altura do bloco e transição; posicionamento influencia antecipação e cobertura.

Escanteios, faltas e pênaltis reposicionam atletas e bola gradualmente. Messi recebe a camisa 10 e prioridade nessas cobranças, se estiver em campo. Nas disputas ele é o primeiro cobrador e participa do rodízio normal. Os pênaltis são trajetórias físicas; não entram nos gols da partida. Existe um limite excepcional e explícito de disputa, com evento de desempate técnico, para impedir simulações infinitas.

## Atributos e estatísticas

O catálogo de 170 jogadores permanece intacto. `profiles.py` aproveita cada atributo numérico cadastrado e estima os ausentes a partir do overall e da posição, com offsets públicos no código. O perfil identifica cada origem como `registered` ou `estimated`; os valores estimados ficam somente na partida, sem sobrescrever o banco. A escalação permite consultar todas as notas e origens. Não há alegação de ratings oficiais.

Eventos são consequência das ações e contatos físicos. Tentativa de passe é registrada no lançamento; sua conclusão só é registrada no contato ou saída. O redutor comum calcula estatísticas finais e parciais. Posse acumula os intervalos físicos de controle da bola; distância soma o deslocamento integrado por atleta. Gols, assistências, chutes, bloqueios, defesas, faltas e cartões vêm dos respectivos acontecimentos. Não há uso de uma API generativa.

## Reprodução e reconexão

O cursor do servidor avança no tempo físico e só publica acontecimentos e frames já liberados. A janela de recuperação cobre cerca de dois segundos reais de reprodução, sem semente, placar final ou posições futuras. O servidor informa a taxa ao cliente. No motor v3, as velocidades correspondem a seis/três/um minuto e meio de duração total (lenta/normal/rápida). Partidas dos motores anteriores preservam o cálculo de velocidade antigo. Velocidade afeta apenas a reprodução, preservando o resultado.

`ReplayBuffer` reúne janelas sem reiniciar animações, avança em passos de 1/60 s e interpola snapshots para `requestAnimationFrame`, com buffer inicial de 1,25 s. O relógio MM:SS é interpolado do tempo de jogo dos frames e compartilhado com o placar por uma assinatura leve. O mesmo fator acelera posições e relógio. A exibição de todos os segundos pressupõe FPS suficiente para o ritmo escolhido; partidas com mais minutos lógicos passam mais rápido para caber nos três minutos. Se faltar rede, não extrapola resultados nem acumula passos atrasados. Instante e movimento reduzido mostram o último estado disponível. Partidas persistidas sobrevivem a reconexões.

## Limites do modelo

Futebol simplificado para cinco atletas, em campo de 100×64 unidades. Sem impedimentos, substituições, lesões ou controle manual. Contatos de corpo usam separação e disputas por proximidade, sem solver de corpos rígidos. A bola usa física 2D no plano, sem altura ou efeito. Não é um modelo calibrado contra campeonatos profissionais. 60 FPS é objetivo de renderização, dependente do navegador e dispositivo; a física mantém 60 Hz independentemente disso. Rede interrompida ou FPS muito baixo podem exigir recuperação do relógio; o modo instantâneo deliberadamente pula a reprodução.

Referências e resultados de validação: [SOURCES.md](SOURCES.md) e [VALIDATION.md](VALIDATION.md).


## Desempenho e persistência (v0.5.2)

Quando todos os times estão completos, a aplicação antecipa a preparação em um processo separado. O resultado só é utilizado se escalações, táticas e configurações ainda corresponderem à entrada; mudanças rápidas não enfileiram um cálculo por clique. O início ainda aguarda um cálculo válido se a preparação não terminou. Nenhum resultado é publicado antes do avanço do campeonato.

Os snapshots do SQLite mantêm o progresso compacto na tabela `rooms` e referenciam os quadros imutáveis em `room_replays`. As duas gravações são transacionais. Quadros são inseridos apenas uma vez e recuperados integralmente ao reiniciar; snapshots antigos com quadros embutidos são lidos e normalizados na próxima gravação. A promoção da final reutiliza os quadros já existentes. O backup continua sendo do mesmo arquivo SQLite completo.

A física mantém 60 Hz: coeficientes de movimento são calculados por minuto lógico e contatos distantes são descartados antes do cálculo de distância. Avaliações táticas continuam consultando os atributos atuais. A opção `hide_overall` altera a exibição, mantendo as notas internas e a edição administrativa.
