"""Authoritative draft rules. Call mutations while holding the room lock."""
import json
import random
import secrets
import string
import time
from pathlib import Path
from .settings import DEFAULTS, SPEEDS, validate_settings, catalog_for_mode
from .tournament.service import create_tournament, advance, public_tournament
from .catalog import decorate_media
from copy import deepcopy
from .simulation.pitch import project_pitch

DATA = Path(__file__).resolve().parents[1] / 'data'
ROUNDS = [('GK', 'Goleiro'), ('DEF', 'Defensor'), ('MID', 'Meio-campista'), ('FWD', 'Atacante 1'), ('FWD', 'Atacante 2')]


class RuleError(ValueError):
    pass


class Game:
    def __init__(self, storage, duration=15, clock=time.time):
        if duration <= 0:
            raise ValueError('AUCTION_SECONDS deve ser positivo.')
        self.storage, self.duration, self.clock = storage, duration, clock
        self.rooms = storage.load()
        self.catalog = storage.catalog(json.loads((DATA / 'players.json').read_text(encoding='utf-8')))
        self.media = json.loads((DATA / 'photos.json').read_text(encoding='utf-8')) if (DATA / 'photos.json').exists() else {}
        for room in self.rooms.values():
            # Recover exposure history from older snapshots as well as purchases.
            seen = set(room.get('used', []))
            by_name = {p['name']: p['id'] for p in room.get('draft_catalog', self.catalog)}
            for entry in room.get('history', []):
                pid = entry.get('player_id') or by_name.get(entry.get('player'))
                if pid:
                    seen.add(pid)
            if room.get('auction'):
                seen.add(room['auction']['player']['id'])
            room['used'] = sorted(seen)
            if room['phase'] == 'auction':
                room.setdefault('draft_catalog', deepcopy(self.catalog))
            room['settings'] = {**DEFAULTS, 'auction_seconds': duration, **room.get('settings', {})}
            room.setdefault('tournament', None)
            if room['tournament']:
                for match in room['tournament']['matches']:
                    if not match.get('engine') and match['events'] and 'pitch' not in match['events'][0]:
                        project_pitch(match['teams'], match['events'])
            for member in room['members']:
                member['connected'] = bool(member.get('is_bot'))
                member.setdefault('tactic', 'balanced')
                for i, signing in enumerate(member['team']):
                    signing.setdefault('slot', i)

    def save(self, room):
        self.storage.save(room)

    def room(self, code):
        if code not in self.rooms:
            raise RuleError('Sala não encontrada. Confira o código.')
        return self.rooms[code]

    def member(self, room, token):
        if not isinstance(token, str):
            raise RuleError('Identidade inválida.')
        member = next((m for m in room['members'] if not m.get('is_bot') and secrets.compare_digest(m['token'], token)), None)
        if not member:
            raise RuleError('Identidade inválida. Entre na sala novamente.')
        return member

    def join(self, name, code=None, catalog_mode='all'):
        name = name.strip()
        if not 1 <= len(name) <= 24:
            raise RuleError('Use um nome de 1 a 24 caracteres.')
        if code is None:
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
            while code in self.rooms:
                code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
            room = dict(code=code, phase='lobby', members=[], round=-1, queue=[], auction=None, used=[], history=[])
            room.update(settings={**DEFAULTS, 'auction_seconds': self.duration}, tournament=None)
            room['settings'] = validate_settings(room['settings'], {'catalog_mode': catalog_mode}, self.catalog)
            self.rooms[code] = room
        else:
            room = self.room(code)
        if room['phase'] != 'lobby':
            raise RuleError('Esta sala já iniciou o draft.')
        if len(room['members']) >= room['settings']['participants']:
            raise RuleError('A sala já atingiu o limite de participantes configurado.')
        if any(m['name'].casefold() == name.casefold() for m in room['members']):
            raise RuleError('Este nome já está em uso na sala.')
        member = dict(id=secrets.token_hex(8), token=secrets.token_urlsafe(32), name=name, coins=room['settings']['starting_coins'], team=[], connected=False, tactic='balanced')
        room['members'].append(member)
        self.save(room)
        return room, member

    def start(self, room, member):
        if room['phase'] != 'lobby':
            raise RuleError('O draft já começou.')
        if member['id'] != room['members'][0]['id']:
            raise RuleError('Somente o anfitrião pode iniciar.')
        if len(room['members']) != room['settings']['participants'] or not all(m['connected'] for m in room['members']):
            raise RuleError('Aguarde todos os participantes configurados se conectarem.')
        pool = catalog_for_mode(self.catalog, room['settings']['catalog_mode'])
        counts = {pos: sum(p['position'] == pos for p in pool) for pos in ('GK', 'DEF', 'MID', 'FWD')}
        teams = 2 if room['settings']['participants'] == 2 else 4
        if any(counts[pos] < teams * (2 if pos == 'FWD' else 1) for pos in counts):
            raise RuleError('O catálogo foi alterado e faltam jogadores para estas configurações. Reduza as cartas por rodada ou revise as posições.')
        room['phase'] = 'auction'
        if room['settings']['participants'] == 3:
            room['members'].append(dict(id='bot_' + secrets.token_hex(8), token=secrets.token_urlsafe(32),
                                        name='Draft Bot' if not any(m['name'].casefold() == 'draft bot' for m in room['members']) else 'Draft Bot · CPU',
                                        coins=room['settings']['starting_coins'], team=[], connected=True,
                                        tactic='balanced', is_bot=True))
        room['draft_catalog'] = deepcopy(pool)
        self.next_round(room)

    def filled(self, member, slot):
        return any(s.get('slot', i) == slot for i, s in enumerate(member['team']))

    def assign_reserve(self, room, member, slot):
        position = ROUNDS[slot][0]
        pool = room.get('draft_catalog', catalog_for_mode(self.catalog, room['settings']['catalog_mode']))
        choices = sorted([p for p in pool if p['position'] == position and p['id'] not in room['used']], key=lambda p: (p['overall'], p['id']))[:4]
        if not choices:
            raise RuleError('Não há jogadores disponíveis para completar essa posição.')
        player = random.choice(choices)
        member['team'].append(dict(player=player, price=0, reserve=True, slot=slot))
        member['team'].sort(key=lambda s: s['slot'])
        room['used'].append(player['id'])

    def configure(self, room, member, patch):
        if member['id'] != room['members'][0]['id'] or room['phase'] != 'lobby':
            raise RuleError('Somente o anfitrião pode configurar a sala antes do draft.')
        try:
            settings = validate_settings(room['settings'], patch, self.catalog)
        except ValueError as error:
            raise RuleError(str(error)) from error
        if settings['participants'] < len(room['members']):
            raise RuleError('Não é possível reduzir o limite abaixo das pessoas que já entraram na sala.')
        room['settings'] = settings
        for m in room['members']:
            m['coins'] = settings['starting_coins']
        self.save(room)

    def validate_tournament(self, room, member):
        if member['id'] != room['members'][0]['id'] or room['phase'] != 'teams' or any(len(m['team']) != 5 for m in room['members']):
            raise RuleError('O anfitrião pode iniciar quando todos os times tiverem cinco jogadores.')

    def build_tournament(self, room, member):
        self.validate_tournament(room, member)
        return create_tournament(room['members'], room['settings'], secrets.randbits(48), self.clock())

    def tournament_action(self, room, member, action, value=None, prepared=None):
        if action == 'complete_team':
            if room['phase'] != 'teams':
                raise RuleError('Complete a escalação após o draft.')
            for slot in range(5):
                if not self.filled(member, slot):
                    self.assign_reserve(room, member, slot)
        elif action == 'tactic':
            if room['phase'] not in ('lobby', 'teams') or value not in ('balanced', 'attacking', 'defensive', 'counter'):
                raise RuleError('A tática só pode ser alterada antes do campeonato.')
            member['tactic'] = value
        else:
            if member['id'] != room['members'][0]['id']:
                raise RuleError('Somente o anfitrião controla a reprodução.')
            if action == 'start_tournament':
                if room['phase'] != 'teams' or any(len(m['team']) != 5 for m in room['members']):
                    raise RuleError('Todos os times precisam de cinco jogadores antes do campeonato.')
                room['tournament'] = prepared or self.build_tournament(room, member)
                room['tournament']['next_at'] = self.clock()
                room['phase'] = 'tournament'
            elif action == 'playback_speed':
                if room['phase'] != 'tournament' or not isinstance(value, str) or value not in SPEEDS:
                    raise RuleError('Velocidade de reprodução inválida.')
                room['tournament']['speed'] = value
                room['tournament']['next_at'] = self.clock()
            else:
                raise RuleError('Ação desconhecida.')
        self.save(room)

    def next_round(self, room):
        room['round'] += 1
        if room['round'] == 5:
            room['phase'], room['auction'] = 'teams', None
            room.pop('bot_state', None)
            for member in room['members']:
                if member.get('is_bot'):
                    for slot in range(5):
                        if not self.filled(member, slot):
                            self.assign_reserve(room, member, slot)
            return
        position = ROUNDS[room['round']][0]
        available = [p for p in room.get('draft_catalog', self.catalog) if p['position'] == position and p['id'] not in room['used']]
        count = room['settings']['cards_per_round']
        # Leave unseen athletes to fill every remaining slot, even if nobody bids.
        remaining_slots = len(room['members']) * (2 if room['round'] == 3 else 1)
        count = min(count, max(0, len(available) - remaining_slots))
        room['queue'] = random.sample(available, count) if room['settings']['random_order'] else list(reversed(available[:count]))
        self.next_card(room)

    def next_card(self, room):
        if all(self.filled(m, room['round']) for m in room['members']):
            # Unshown queued cards remain available for later slots (second FWD).
            room['queue'] = []
            self.next_round(room)
            return
        room['queue'] = [p for p in room['queue'] if p['id'] not in room['used']]
        if not room['queue']:
            position = ROUNDS[room['round']][0]
            for member in room['members']:
                if not self.filled(member, room['round']) and room['settings']['auto_reserves']:
                    self.assign_reserve(room, member, room['round'])
            self.next_round(room)
            return
        room['auction'] = dict(id=secrets.token_hex(8), player=room['queue'].pop(), bid=0, leader=None, passed=[], deadline=self.clock() + room['settings']['auction_seconds'])
        room['used'].append(room['auction']['player']['id'])
        room.pop('bot_state', None)

    def bot_tick(self, room):
        bot = next((m for m in room['members'] if m.get('is_bot')), None)
        auction = room['auction']
        if not bot or self.filled(bot, room['round']) or bot['id'] in auction['passed']:
            return False
        state = room.get('bot_state')
        if not state or state['auction_id'] != auction['id']:
            # Modest per-slot budget, weighted by the visible card's quality.
            quality = max(.6, min(1.6, auction['player']['overall'] / 80))
            room['bot_state'] = dict(auction_id=auction['id'], next_at=self.clock()+1,
                                     ceiling=min(bot['coins'], int(bot['coins'] / (5-len(bot['team'])) * quality)))
            return False
        if self.clock() < state['next_at'] or auction['leader'] == bot['id']:
            return False
        state['next_at'] = self.clock()+1
        amount = auction['bid'] + room['settings']['bid_increment'] if auction['bid'] else room['settings']['minimum_bid']
        if amount <= state['ceiling']:
            self.action(room, bot, 'bid', auction['id'], amount)
        else:
            self.action(room, bot, 'pass', auction['id'])
        return True

    def action(self, room, member, action, auction_id=None, amount=None):
        if action == 'start':
            self.start(room, member)
            self.save(room)
            return
        auction = room['auction']
        if room['phase'] != 'auction' or not auction or auction['id'] != auction_id:
            raise RuleError('Esta carta não está mais em leilão.')
        if self.clock() >= auction['deadline']:
            raise RuleError('O tempo desta carta terminou.')
        if self.filled(member, room['round']):
            raise RuleError('Você já preencheu a vaga desta rodada.')
        if member['id'] in auction['passed']:
            raise RuleError('Você já passou esta carta.')
        if action == 'pass':
            if auction['leader'] == member['id']:
                raise RuleError('O maior lance continua válido até encerrar a carta.')
            auction['passed'].append(member['id'])
        elif action == 'bid':
            minimum = auction['bid'] + room['settings']['bid_increment'] if auction['bid'] else room['settings']['minimum_bid']
            if type(amount) is not int or amount < minimum or amount > member['coins']:
                raise RuleError('O lance deve superar o atual e caber no seu saldo.')
            auction['bid'], auction['leader'] = amount, member['id']
        else:
            raise RuleError('Ação desconhecida.')
        # The current leader is not a challenger; their standing bid remains valid.
        if not any(not self.filled(m, room['round']) and m['id'] != auction['leader']
                   and m['id'] not in auction['passed'] for m in room['members']):
            self.close_card(room, auction['id'])
        self.save(room)

    def close_card(self, room, auction_id):
        """Idempotent transition. Caller holds the existing per-room server lock."""
        auction = room.get('auction')
        if room['phase'] != 'auction' or not auction or auction['id'] != auction_id:
            return False
        # No detached timer exists: replacing this auction invalidates its deadline.
        room['auction'] = None
        if auction['leader']:
            winner = next(m for m in room['members'] if m['id'] == auction['leader'])
            winner['coins'] -= auction['bid']
            winner['team'].append(dict(player=auction['player'], price=auction['bid'], reserve=False, slot=room['round']))
        room['history'].append(dict(player_id=auction['player']['id'], player=auction['player']['name'], winner=auction['leader'], price=auction['bid']))
        self.next_card(room)
        return True

    def tick(self, room):
        if room['phase'] == 'tournament':
            changed = advance(room['tournament'], room['settings'], self.clock())
            if changed:
                if room['tournament']['completed']:
                    room['phase'] = 'finished'
                self.save(room)
            return changed
        if room['phase'] != 'auction':
            return False
        if self.clock() < room['auction']['deadline']:
            return self.bot_tick(room)
        self.close_card(room, room['auction']['id'])
        self.save(room)
        return True

    def public(self, room):
        state = {**{k: v for k, v in room.items() if k not in ('members', 'queue', 'used', 'tournament', 'draft_catalog', 'bot_state')},
                'tournament': public_tournament(room.get('tournament')),
                'members': [{k: v for k, v in m.items() if k != 'token'} for m in room['members']],
                'round_name': ROUNDS[room['round']][1] if 0 <= room['round'] < 5 else '',
                'cards_left': len(room['queue']), 'server_time': self.clock()}
        return decorate_media(state, self.media)
