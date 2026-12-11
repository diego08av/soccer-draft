"""Rebuild committed local catalogs; no network access or scraping.

Historical affiliations: FIFA Club World Cup 2025 squad list (2025-07-04).
Positions are adapted to the game's four roles; ratings are our own estimates.
"""
import json
from pathlib import Path

SOURCE = 'https://fdp.fifa.org/assetspublic/ce233/pdf/SquadLists-English.pdf'
# Name | nationality | historical club | game position
ROSTER = '''Courtois|Bélgica|Real Madrid|GK
Neuer|Alemanha|Bayern|GK
Donnarumma|Itália|PSG|GK
Ederson|Brasil|Manchester City|GK
Bounou|Marrocos|Al Hilal|GK
Oblak|Eslovênia|Atlético|GK
Sommer|Suíça|Inter|GK
Trubin|Ucrânia|Benfica|GK
Rüdiger|Alemanha|Real Madrid|DEF
Militão|Brasil|Real Madrid|DEF
Hakimi|Marrocos|PSG|DEF
Marquinhos|Brasil|PSG|DEF
Pacho|Equador|PSG|DEF
Rúben Dias|Portugal|Manchester City|DEF
Gvardiol|Croácia|Manchester City|DEF
Bastoni|Itália|Inter|DEF
Pavard|França|Inter|DEF
Upamecano|França|Bayern|DEF
Kim Min-jae|Coreia do Sul|Bayern|DEF
Koulibaly|Senegal|Al Hilal|DEF
Bellingham|Inglaterra|Real Madrid|MID
Valverde|Uruguai|Real Madrid|MID
Modrić|Croácia|Real Madrid|MID
Vitinha|Portugal|PSG|MID
Fabián Ruiz|Espanha|PSG|MID
João Neves|Portugal|PSG|MID
Rodri|Espanha|Manchester City|MID
Gündoğan|Alemanha|Manchester City|MID
Musiala|Alemanha|Bayern|MID
Kimmich|Alemanha|Bayern|MID
Barella|Itália|Inter|MID
Çalhanoğlu|Turquia|Inter|MID
Mbappé|França|Real Madrid|FWD
Vinícius Júnior|Brasil|Real Madrid|FWD
Rodrygo|Brasil|Real Madrid|FWD
Gonzalo García|Espanha|Real Madrid|FWD
Dembélé|França|PSG|FWD
Kvaratskhelia|Geórgia|PSG|FWD
Doué|França|PSG|FWD
Barcola|França|PSG|FWD
Haaland|Noruega|Manchester City|FWD
Foden|Inglaterra|Manchester City|FWD
Kane|Inglaterra|Bayern|FWD
Olise|França|Bayern|FWD
Coman|França|Bayern|FWD
Lautaro Martínez|Argentina|Inter|FWD
Thuram|França|Inter|FWD
Messi|Argentina|Inter Miami|FWD
Griezmann|França|Atlético|FWD
Julián Álvarez|Argentina|Atlético|FWD'''


def attributes(position, overall, index):
    profiles = {
        'GK': [25, 64, 40, 48, 38, 75, 83, 70, 85, 78],
        'DEF': [42, 70, 60, 72, 86, 83, 80, 82, None, 85],
        'MID': [72, 88, 84, 76, 65, 74, 84, 86, None, 62],
        'FWD': [88, 78, 87, 88, 32, 76, 89, 78, None, 74],
    }
    keys = ['finishing', 'passing', 'dribbling', 'pace', 'defending', 'physical', 'positioning', 'stamina', 'reflexes', 'aerial']
    return {k: None if v is None else max(10, min(95, v + overall - 86 + (index % 5) - 2)) for k, v in zip(keys, profiles[position])}


def record(pid, name, nationality, club, position, overall, index, reserve=False):
    return dict(id=pid, name=name, nationality=nationality, club=club, position=position,
                overall=overall, attributes=attributes(position, overall, index), market_value=None,
                updated_at='2026-10-31', affiliation_as_of=None if reserve else '2025-07-04',
                source='Personagem fictício do Football Draft' if reserve else SOURCE,
                ratings_source='Avaliações próprias estimadas do Football Draft; não oficiais',
                image_path='/placeholder.svg', image_license='Arte original do projeto — CC0', fictional=reserve)


def build():
    players = [record(f'p{i:03}', *line.split('|'), 83 + i % 10, i) for i, line in enumerate(ROSTER.splitlines(), 1)]
    reserves = [record(f'r{pos}{i}', f'Base {pos} {i:02}', 'Fictícia', 'Academia Draft', pos, 57 + i % 9, i, True)
                for pos in ['GK', 'DEF', 'MID', 'FWD'] for i in range(1, 13)]
    for name, records in [('players', players), ('reserves', reserves)]:
        Path(__file__).with_name(name + '.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    raise SystemExit('Gerador legado desativado. O catálogo ativo vem da planilha; use backend/scripts/import_player_workbook.py.')
