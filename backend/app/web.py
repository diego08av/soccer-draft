"""Serve the production React build without exposing backend or SQLite files."""
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse


def register_frontend(app, directory):
    root = Path(directory).resolve()
    if not (root / 'index.html').is_file():
        raise RuntimeError(f'Build do frontend não encontrado em {root}. Execute npm run build.')

    @app.get('/{path:path}', include_in_schema=False)
    async def frontend(path: str):
        # Unknown API/socket URLs must never return an HTML page with status 200.
        if path.split('/')[0] in ('api', 'ws'):
            raise HTTPException(status_code=404, detail='Endereço não encontrado.')
        target = (root / path).resolve()
        if not target.is_relative_to(root) or any(part.startswith('.') for part in Path(path).parts):
            raise HTTPException(status_code=404)
        if target.is_file():
            # Windows may not register WebP; don't return octet-stream for photos.
            media_type = {'.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg'}.get(target.suffix.lower())
            return FileResponse(target, media_type=media_type)
        if path and Path(path).suffix:
            raise HTTPException(status_code=404)
        return FileResponse(root / 'index.html', headers={'Cache-Control': 'no-cache'})
