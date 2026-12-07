import os

from fastapi import APIRouter
from fastapi.responses import FileResponse

PAGINA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'index.html')

router = APIRouter(tags=['Interface'])


@router.get('/', include_in_schema=False)
def pagina_inicial():
    """Interface web para coletar e ler as notícias."""
    return FileResponse(PAGINA)
