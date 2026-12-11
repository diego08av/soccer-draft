"""Narration is a deterministic rendering of computed events, never a score generator."""
def narrate(event, names, teams):
    kind = event['type']
    player = names.get(event.get('player_id'), 'Jogador')
    team = teams.get(event.get('team_id'), 'Time')
    target = names.get(event.get('target_id'), 'o companheiro')
    templates = {
        'pass_attempt': [f'{player} procura {target}' + (' em profundidade.' if event.get('through') else ' com um passe.')],
        'set_piece': [f'{player} se prepara para cobrar ' + {'corner':'o escanteio.','penalty':'o pênalti.','free_kick':'a falta.'}.get(event.get('restart'),'a bola parada.')],
        'throw_in': [f'Bola pela lateral. Reposição para {team}.'],
        'block': [f'{player} bloqueia a finalização.'],
        'tracking': [''],
        'shootout_attempt': [f'{player} corre para a cobrança.'],
        'shootout_tiebreak': ['Limite excepcional de cobranças atingido; desempate técnico registrado.'],
        'kickoff': ['Bola rolando! Começa a disputa.', 'Apita o árbitro. Está valendo!'],
        'possession': [f'{team} trabalha a bola com {player}.'],
        'pass': [f'{player} procura {target}' + (' em lançamento longo.' if event.get('long') else ' com um passe.') + (' Passe completo.' if event.get('success') else ' A defesa corta!')],
        'dribble': [f'{player} tenta a jogada individual. ' + ('Supera a marcação!' if event.get('success') else 'A defesa leva a melhor.')],
        'interception': [f'{player} antecipa a jogada e intercepta.', f'Boa leitura de {player}: passe interceptado.'],
        'tackle': [f'{player} recupera com um desarme.', f'Desarme preciso de {player}!'],
        'counter_attack': [f'{team} acelera! {player} puxa o contra-ataque.'],
        'shot': [f'{player} finaliza' + (' no gol!' if event.get('on_target') else ' em direção à meta!')],
        'save': [f'{"DEFESA ESPETACULAR! " if event.get("difficult") else "Boa defesa! "}{player} evita o gol.'],
        'woodwork': [f'NA TRAVE! {player} quase marca.'],
        'corner': [f'Escanteio para {team}.'],
        'foul': [f'{player} comete falta. O árbitro interrompe a jogada.'],
        'yellow_card': [f'Cartão amarelo para {player}.'],
        'red_card': [f'EXPULSO! {player} deixa o campo' + (' pelo segundo amarelo.' if event.get('reason') == 'second_yellow' else ' após cartão vermelho direto.')],
        'penalty_awarded': [f'PÊNALTI para {team}!'],
        'goal': [f'GOOOOOL! {player} marca para {team}!' + (f' Assistência de {names[event["assist_id"]]}.' if event.get('assist_id') else ''), f'É REDE! Gol de {player} para {team}!' + (f' Passe decisivo de {names[event["assist_id"]]}.' if event.get('assist_id') else '')],
        'stoppage_time': [f'Mais {event.get("minutes", 0)} minutos de acréscimos.'],
        'halftime': ['Intervalo! Os times recuperam o fôlego.'],
        'extra_time_start': ['Tudo igual! Vamos à prorrogação.'],
        'extra_halftime': ['Intervalo da prorrogação.'],
        'shootout_start': ['O empate persiste. A vaga será decidida nos pênaltis!'],
        'shootout_kick': [f'{player} na cobrança: ' + ('converte!' if event.get('success') else 'não marcou!')],
        'fulltime': [f'Fim de jogo! {teams.get(event.get("winner_id"), "Vencedor")} avança.'],
        'minute_end': [f'{event["minute"]} minutos de jogo.'],
    }
    choices = templates.get(kind, [kind])
    return choices[event['id'] % len(choices)]
