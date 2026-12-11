"""Non-destructive catalog merge and optional local media metadata."""
from copy import deepcopy

WEIGHTS = {
    'GK': {'reflexes': .40, 'positioning': .25, 'aerial': .20, 'passing': .10, 'physical': .05},
    'DEF': {'defending': .35, 'positioning': .20, 'physical': .15, 'aerial': .15, 'pace': .10, 'passing': .05},
    'MID': {'passing': .30, 'dribbling': .20, 'positioning': .15, 'stamina': .15, 'defending': .10, 'pace': .10},
    'FWD': {'finishing': .35, 'positioning': .20, 'dribbling': .15, 'pace': .15, 'aerial': .10, 'passing': .05},
}


def own_overall(player):
    if player.get('rating_mode') == 'overall_only':
        return player['overall']
    return round(sum((player['attributes'].get(key) or 0) * weight for key, weight in WEIGHTS[player['position']].items()))


def merge_ratings(players, updates, replace=False):
    """Accept explicit IDs + documented rights; never match by similar names."""
    result = deepcopy(players)
    index = {p['id']: p for p in result}
    seen = set()
    allowed = {'id', 'overall', 'attributes', 'ratings_source', 'ratings_edition', 'ratings_license', 'ratings_updated_at'}
    for update in updates:
        pid = update.get('id')
        if pid not in index or pid in seen or set(update) - allowed:
            raise ValueError('ID desconhecido/duplicado ou campo não permitido na importação.')
        seen.add(pid)
        for required in ('ratings_source', 'ratings_edition', 'ratings_license', 'ratings_updated_at'):
            if not isinstance(update.get(required), str) or not update[required].strip():
                raise ValueError('Importação requer fonte, edição, licença e data verificadas.')
        player = index[pid]
        previous = {k: deepcopy(player.get(k)) for k in ('overall', 'attributes', 'ratings_source', 'ratings_edition', 'ratings_license', 'ratings_updated_at')}
        fields = dict(update.get('attributes', {}))
        if not fields and 'overall' not in update:
            raise ValueError('Nenhuma nota informada.')
        if set(fields) - set(player['attributes']):
            raise ValueError('Atributo desconhecido.')
        for value in [*fields.values(), *([update['overall']] if 'overall' in update else [])]:
            if type(value) is not int or not 0 <= value <= 99:
                raise ValueError('Ratings devem ser inteiros entre 0 e 99; campos nulos não substituem notas.')
        changed = False
        for key, value in fields.items():
            if replace or player['attributes'].get(key) is None:
                player['attributes'][key] = value
                changed = True
        if 'overall' in update and (replace or player.get('overall') is None):
            player['overall'] = update['overall']
            changed = True
        if changed:
            player.setdefault('ratings_history', []).append(previous)
            for key in ('ratings_source', 'ratings_edition', 'ratings_license', 'ratings_updated_at'):
                player[key] = update[key]
    return result


def decorate_media(value, media):
    if isinstance(value, list):
        return [decorate_media(v, media) for v in value]
    if isinstance(value, dict):
        result = {k: decorate_media(v, media) for k, v in value.items()}
        if 'attributes' in result and 'position' in result and result.get('id') in media:
            photo = media[result['id']]
            if photo.get('available'):
                result.update(image_path=photo['local_path'], image_source=photo['source'],
                              image_license=photo['license'], image_author=photo['author'],
                              image_license_url=photo['license_url'], image_changes=photo['changes'])
                if photo.get('provenance'):
                    result.update(image_provenance=photo['provenance'],image_credit_status=photo.get('credit_status','pending'))
        return result
    return value
