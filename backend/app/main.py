import asyncio
import logging
import os
import secrets
import json
from copy import deepcopy
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .game import Game, RuleError
from .storage import Storage
from .web import register_frontend
from .admin import register_admin
from .tournament.service import create_tournament

logging.basicConfig(level=logging.INFO)
log = logging.getLogger('football-draft')


def create_app(db_path=None, duration=None, frontend_dir=None, admin_config=None, admin_hash=None):
    database = db_path or os.getenv('DRAFT_DB', str(Path(__file__).resolve().parents[1] / 'draft.db'))
    storage = Storage(database)
    game = Game(storage, duration=duration or int(os.getenv('AUCTION_SECONDS', '15')))
    locks = defaultdict(asyncio.Lock)
    sockets = defaultdict(dict)
    simulation_pool = ProcessPoolExecutor(max_workers=1)
    preparations = {}

    def prepare(room):
        """Warm the immutable result as soon as all lineups are ready."""
        if room['phase'] != 'teams' or any(len(m['team']) != 5 for m in room['members']):
            return None
        members = [{k:m[k] for k in ('id','name','team','tactic')} for m in room['members']]
        key = json.dumps([members,room['settings']],sort_keys=True)
        previous = preparations.get(room['code'])
        if previous and previous[0] == key:
            return previous[1]
        if previous and not previous[1].done():
            # Rapid tactic edits must not queue a simulation for every click.
            return None
        if previous:
            previous[1].cancel()
        future = asyncio.get_running_loop().run_in_executor(
            simulation_pool, create_tournament, deepcopy(members),
            deepcopy(room['settings']), secrets.randbits(48), game.clock())
        # Retrieve background exceptions even if a room is abandoned.
        future.add_done_callback(lambda f: f.exception() if not f.cancelled() else None)
        preparations[room['code']] = (key,future)
        return future

    async def broadcast(room):
        message = {'type': 'state', 'room': game.public(room)}
        async def send(member_id, ws):
            try:
                await asyncio.wait_for(ws.send_json(message), timeout=5)
            except Exception:
                log.warning('Falha ao enviar estado da sala %s', room['code'], exc_info=True)
                if sockets[room['code']].get(member_id) is ws:
                    sockets[room['code']].pop(member_id, None)
                    next(m for m in room['members'] if m['id'] == member_id)['connected'] = False
        await asyncio.gather(*(send(member_id, ws) for member_id, ws in list(sockets[room['code']].items())))

    async def ticker():
        while True:
            await asyncio.sleep(.25)
            for room in list(game.rooms.values()):
                # A room preparing its tournament must not block every other room.
                if locks[room['code']].locked():
                    continue
                try:
                    async with locks[room['code']]:
                        if game.tick(room):
                            await broadcast(room)
                except Exception:
                    log.exception('Falha ao avançar sala %s', room['code'])
                    for ws in list(sockets[room['code']].values()):
                        with suppress(Exception):
                            await asyncio.wait_for(ws.send_json({'type': 'error', 'message': 'Não foi possível avançar a partida. O servidor registrou a falha.'}), timeout=5)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(ticker())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        storage.close()
        for _, future in preparations.values():
            future.cancel()
        simulation_pool.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title='Football Draft', version='0.5.2', lifespan=lifespan)
    app.state.game = game
    app.add_middleware(CORSMiddleware, allow_origins=os.getenv('FRONTEND_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(','), allow_methods=['GET', 'POST', 'PUT'], allow_headers=['Content-Type', 'X-Draft-Admin'])

    @app.exception_handler(RuleError)
    async def rule_error(request, error):
        return JSONResponse(status_code=400, content={'detail': str(error)})

    class Entry(BaseModel):
        name: str = Field(min_length=1, max_length=24)
        catalog_mode: Literal['all', 'world', 'brazil'] = 'all'

    @app.get('/api/health')
    async def health():
        return {'status': 'ok', 'version': '0.5.2'}

    @app.get('/api/media-credits')
    async def media_credits():
        return game.media

    @app.post('/api/rooms')
    async def create(entry: Entry):
        room, member = game.join(entry.name, catalog_mode=entry.catalog_mode)
        return {'code': room['code'], 'token': member['token'], 'member_id': member['id']}

    @app.post('/api/rooms/{code}/join')
    async def join(code: str, entry: Entry):
        code = code.upper()
        async with locks[code]:
            room, member = game.join(entry.name, code)
            await broadcast(room)
            return {'code': code, 'token': member['token'], 'member_id': member['id']}

    @app.websocket('/ws/{code}')
    async def websocket(ws: WebSocket, code: str):
        await ws.accept()
        member = room = None
        try:
            # Token in first frame, never in URL or access logs.
            auth = await asyncio.wait_for(ws.receive_json(), timeout=10)
            room = game.room(code.upper())
            member = game.member(room, auth.get('token', ''))
            async with locks[room['code']]:
                old = sockets[room['code']].get(member['id'])
                sockets[room['code']][member['id']] = ws
                if old:
                    await old.close(code=4001, reason='Identidade conectada em outra aba')
                member['connected'] = True
                game.save(room)
                prepare(room)
                await broadcast(room)
            while True:
                data = await ws.receive_json()
                async with locks[room['code']]:
                    if sockets[room['code']].get(member['id']) is not ws:
                        break
                    try:
                        if not isinstance(data, dict):
                            raise RuleError('Mensagem inválida.')
                        action = data.get('type')
                        if not isinstance(action, str):
                            raise RuleError('Tipo de ação inválido.')
                        if action == 'settings':
                            game.configure(room, member, data.get('settings'))
                        elif action in ('complete_team', 'tactic', 'start_tournament', 'playback_speed'):
                            prepared = None
                            if action == 'start_tournament':
                                game.validate_tournament(room, member)
                                future = prepare(room)
                                if future is None:
                                    await preparations[room['code']][1]
                                    future = prepare(room)
                                prepared = await future
                            game.tournament_action(room, member, action, data.get('value'), prepared=prepared)
                            if action == 'start_tournament':
                                preparations.pop(room['code'],None)
                        else:
                            game.action(room, member, action, data.get('auction_id'), data.get('amount'))
                        prepare(room)
                    except RuleError as error:
                        await ws.send_json({'type': 'error', 'message': str(error)})
                    await broadcast(room)
        except (RuleError, ValueError, TypeError, AttributeError, asyncio.TimeoutError) as error:
            await ws.send_json({'type': 'error', 'message': str(error) or 'Mensagem inválida.'})
            await ws.close(code=1008)
        except WebSocketDisconnect:
            pass
        except Exception:
            log.exception('Falha na conexão WebSocket')
            with suppress(Exception):
                await ws.send_json({'type': 'error', 'message': 'Falha no servidor. Reconectando…'})
                await ws.close(code=1011)
        finally:
            if member and sockets[room['code']].get(member['id']) is ws:
                async with locks[room['code']]:
                    sockets[room['code']].pop(member['id'], None)
                    member['connected'] = False
                    game.save(room)
                    await broadcast(room)

    static_directory = frontend_dir or os.getenv('FRONTEND_DIST')
    register_admin(app, game, admin_config or os.getenv('DRAFT_ADMIN_CONFIG', str(Path(database).with_name('admin-auth.json'))), admin_hash)
    if static_directory:
        register_frontend(app, static_directory)

    return app


app = create_app()
