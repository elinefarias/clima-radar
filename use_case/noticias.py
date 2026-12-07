import os
import glob
import json

from entity.extrator_noticias import (
    NoticiasMudancasClimaticas,
    BBCMudancasClimaticas,
    PASTA_DADOS,
    palavras_chave_encontradas,
)


def noticias():
    extrator = NoticiasMudancasClimaticas()
    return extrator.obter_dados_para_llm()


def noticias_bbc():
    extrator = BBCMudancasClimaticas()
    return extrator.obter_dados_para_llm()


def noticias_salvas() -> list:
    """Lê as notícias já coletadas em dados-noticias/, das mais recentes para as mais antigas."""
    resultado = []
    for caminho in glob.glob(os.path.join(PASTA_DADOS, '*.json')):
        try:
            with open(caminho, encoding='utf-8') as f:
                n = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue

        # Arquivos antigos não tinham estes campos.
        if not n.get('fonte'):
            n['fonte'] = 'BBC Brasil' if os.path.basename(caminho).startswith('bbc_') else 'G1 Meio Ambiente'
        if 'palavras_chave_detectadas' not in n:
            n['palavras_chave_detectadas'] = palavras_chave_encontradas(n.get('titulo', ''))
        resultado.append(n)

    resultado.sort(key=lambda n: n.get('data_extracao', ''), reverse=True)
    return resultado
