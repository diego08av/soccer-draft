"""Validated room settings. No client-supplied simulation coefficients."""
DEFAULTS = dict(participants=4, starting_coins=50, auction_seconds=15, cards_per_round=6,
                catalog_mode='all', hide_overall=False,
                minimum_bid=1, bid_increment=1, random_order=True, auto_reserves=True,
                narration_speed='normal', match_minutes=90, simulation_style='balanced',
                detailed_events=True, sound_effects=False, tournament_format='semifinals_final')
CHOICES = dict(participants=(2, 3, 4), starting_coins=(30, 50, 75, 100),
               catalog_mode=('all', 'world', 'brazil'),
               auction_seconds=(10, 15, 20, 30, 45), cards_per_round=(2, 3, 4, 6, 8, 10),
               minimum_bid=(1, 2, 5), bid_increment=(1, 2, 5),
               narration_speed=('slow', 'normal', 'fast', 'instant'), match_minutes=(90,),
               simulation_style=('realistic', 'balanced', 'dynamic'),
               tournament_format=('semifinals_final', 'final_only'))
SPEEDS = dict(slow=2.0, normal=1.0, fast=.25, instant=0.0)


def validate_settings(current, patch, catalog):
    if not isinstance(patch, dict) or not patch or set(patch) - set(DEFAULTS):
        raise ValueError('Configurações desconhecidas ou inválidas.')
    result = {**current, **patch}
    for key, value in result.items():
        if type(value) is not type(DEFAULTS[key]):
            raise ValueError(f'Tipo inválido na configuração {key}.')
        if key in CHOICES and value not in CHOICES[key]:
            raise ValueError(f'Valor inválido na configuração {key}.')
    teams = 2 if result['participants'] == 2 else 4
    if 'participants' in patch and 'cards_per_round' not in patch:
        result['cards_per_round'] = max(teams, result['cards_per_round'])
    if result['cards_per_round'] < teams:
        raise ValueError(f'Escolha pelo menos {teams} cartas por rodada para este formato.')
    result['tournament_format'] = 'final_only' if teams == 2 else 'semifinals_final'
    # Each team can remove a forward before the second forward round.
    selected = catalog_for_mode(catalog, result['catalog_mode'])
    available = {pos: sum(p['position'] == pos for p in selected) for pos in ['GK', 'DEF', 'MID', 'FWD']}
    available['FWD'] -= teams
    if result['cards_per_round'] > min(available.values()):
        raise ValueError('Não há jogadores suficientes no modo escolhido para esse número de cartas.')
    return result


def catalog_for_mode(catalog, mode):
    group = {'world': 'Mundial', 'brazil': 'Brasileirão'}.get(mode)
    return [p for p in catalog if group is None or p.get('group') == group]
