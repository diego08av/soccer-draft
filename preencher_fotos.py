r"""Preenche as fotos do site e exporta uma cópia do Excel, sem alterar ratings.

Instalação: .venv\Scripts\python.exe -m pip install -r requirements-fotos.txt
Uso: .venv\Scripts\python.exe preencher_fotos.py
Só cache local: .venv\Scripts\python.exe preencher_fotos.py --somente-locais
"""
from backend.scripts.photo_pipeline import main

if __name__ == '__main__':
    main()
