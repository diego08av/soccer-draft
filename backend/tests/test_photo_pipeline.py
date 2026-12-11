import hashlib
import importlib.util
import json
from pathlib import Path
import pytest
from app.catalog import decorate_media

spec=importlib.util.spec_from_file_location('photo_pipeline',Path(__file__).resolve().parents[1]/'scripts/photo_pipeline.py')
pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)


@pytest.fixture
def local_photos(tmp_path):
    image=pytest.importorskip('PIL.Image')
    catalog=[dict(id='M003',name='Atleta A',position='GK',attributes={},overall=82,image_path='/placeholder.svg'),
             dict(id='M004',name='Atleta B',position='GK',attributes={},overall=80,image_path='/placeholder.svg')]
    pipeline.write_json(tmp_path/'backend/data/players.json',catalog)
    cache=tmp_path/'fotos_jogadores';cache.mkdir()
    image.new('RGB',(40,60),'red').save(cache/'M003.png')
    image.new('RGB',(40,60),'blue').save(cache/'unknown.png')
    return tmp_path,catalog


def test_local_photos_are_integrated_by_id_without_altering_catalog_or_originals(local_photos):
    root,catalog=local_photos
    original=(root/'fotos_jogadores/M003.png').read_bytes()
    ratings=(root/'backend/data/players.json').read_bytes()
    report=pipeline.integrate_local(root)
    assert report['available']==1 and report['missing']==1 and report['pending_credits']==1
    media=pipeline.read_json(root/'backend/data/photos.json',{})
    public=decorate_media(catalog,media)
    assert public[0]['image_path']=='/players/M003.webp'
    assert public[0]['image_credit_status']=='pending' and public[1]['image_path']=='/placeholder.svg'
    assert media['M003']['author']=='Autor não informado' and not media['M003']['source']
    assert set(media)=={'M003'}
    assert pipeline.integrate_local(root)==report
    assert (root/'fotos_jogadores/M003.png').read_bytes()==original
    assert (root/'backend/data/players.json').read_bytes()==ratings


def test_credits_require_matching_cached_bytes(local_photos):
    root,_=local_photos
    record=dict(author='Autor Teste',license='CC0',license_url='https://creativecommons.org/publicdomain/zero/1.0/',
                source='https://commons.wikimedia.org/wiki/File:Example.png',credit_status='metadata_present',
                cache_path='M003.png',cache_sha256='wrong')
    pipeline.write_json(root/'fotos_jogadores/manifest.json',{'M003':record})
    pipeline.integrate_local(root)
    assert pipeline.read_json(root/'backend/data/photos.json',{})['M003']['credit_status']=='pending'
    record['cache_sha256']=hashlib.sha256((root/'fotos_jogadores/M003.png').read_bytes()).hexdigest()
    pipeline.write_json(root/'fotos_jogadores/manifest.json',{'M003':record})
    pipeline.integrate_local(root)
    assert pipeline.read_json(root/'backend/data/photos.json',{})['M003']['author']=='Autor Teste'


def test_rejected_nonportrait_stays_in_original_cache_but_is_not_published(local_photos):
    root,_=local_photos
    pipeline.integrate_local(root)
    pipeline.write_json(root/'backend/data/photo_overrides.json',{'M003':{'reject_original':True}})
    assert pipeline.integrate_local(root)['available']==0
    assert not (root/'frontend/public/players/M003.webp').exists()
    assert (root/'fotos_jogadores/M003.png').exists()


def test_path_traversal_id_is_rejected(tmp_path):
    pytest.importorskip('PIL.Image')
    pipeline.write_json(tmp_path/'backend/data/players.json',[dict(id='../outside',name='Invalid')])
    with pytest.raises(ValueError):pipeline.integrate_local(tmp_path)


@pytest.mark.parametrize('status',[403,429])
def test_remote_denial_is_not_retried(status):
    class Session:
        calls=0
        def get(self,*args,**kwargs):
            self.calls+=1
            return type('Response',(),{'status_code':status})()
    session=Session()
    with pytest.raises(pipeline.RemoteBlocked):pipeline.api(session,'https://example.invalid',{})
    assert session.calls==1
