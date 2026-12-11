import json
from pathlib import Path
import pytest
from app.catalog import merge_ratings, own_overall, decorate_media


@pytest.fixture
def players():
    return json.loads((Path(__file__).resolve().parents[1] / 'data/archives/players-legacy-v1.json').read_text(encoding='utf-8'))


def update():
    return dict(id='p001', overall=91, attributes={'passing': 80}, ratings_source='licensed-provider',
                ratings_license='contract-123', ratings_edition='2026', ratings_updated_at='2026-10-31')


def test_import_preserves_valid_data_and_ids(players):
    assert merge_ratings(players, [update()]) == players
    merged = merge_ratings(players, [update()], replace=True)
    assert len(merged) == len(players) == 50
    assert [p['id'] for p in merged] == [p['id'] for p in players]
    assert merged[0]['overall'] == 91 and merged[0]['attributes']['passing'] == 80
    assert merged[1:] == players[1:]
    assert merged[0]['name'] == players[0]['name']
    assert merged[0]['ratings_history'][0]['overall'] == players[0]['overall']
    assert merged[0]['ratings_history'][0]['attributes'] == players[0]['attributes']
    assert all(0 <= own_overall(p) <= 99 for p in players)


@pytest.mark.parametrize('patch', [{'overall': 100}, {'overall': True}, {'id': 'unknown'}, {'overall': None}, {'ratings_license': ''}, {'club': 'Unwanted overwrite'}, {'attributes': {'made_up': 90}}])
def test_bad_import_is_rejected(players, patch):
    with pytest.raises(ValueError):
        merge_ratings(players, [{**update(), **patch}], replace=True)


def test_media_uses_exact_ids_and_available_files(players):
    metadata = dict(available=True, local_path='/players/p001.jpg', source='commons', license='CC BY-SA 4.0', author='Author', license_url='license', changes='None')
    result = decorate_media(players[:2], {'p001': metadata})
    assert result[0]['image_path'] == '/players/p001.jpg'
    assert result[1]['image_path'] == '/placeholder.svg'
    assert players[0]['image_path'] == '/placeholder.svg'
    assert decorate_media(players[:2], {'p001': {**metadata, 'available': False}}) == players[:2]
