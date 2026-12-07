import os
import re
import json
import time
import hashlib
import logging
import unicodedata
from datetime import datetime

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

PASTA_DADOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dados-noticias')

# Padrões aplicados sobre o texto normalizado (minúsculo e sem acentos).
PADROES_CLIMA = [
    r'\bclim',                  # clima, climática, climatologia
    r'\baquecimento',
    r'efeito estufa',
    r'\bcarbono', r'\bco2\b', r'\bmetano\b',
    r'\bemiss',                 # emissão, emissões
    r'\btemperatura', r'\bcalor\b', r'\bonda de calor',
    r'\bsecas?\b', r'\bestiagem',
    r'\benchente', r'\binunda', r'\bciclone', r'\bfuracao', r'\btempestade',
    r'\bincendios? florest', r'\bqueimada',
    r'\bdesmat',                # desmatamento
    r'\bcop ?\d+\b', r'\bcop\b',
    r'\bcombustive(l|is) fosse(l|is)', r'\bpetroleo',
    r'\bgeleira', r'\bderretimento', r'\bnivel do mar',
    r'\benergia (limpa|renovave[il]s?|solar|eolica)',
    r'\btransicao energetica',
]
_REGEX_CLIMA = re.compile('|'.join(PADROES_CLIMA))

# Descrições de RSS podem trazer o texto quase inteiro: nelas um termo solto não basta.
MIN_TERMOS_DESCRICAO = 3


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('ascii')
    return sem_acento.lower()


def palavras_chave_encontradas(texto: str) -> list:
    """Retorna os termos climáticos encontrados no texto (sem repetição)."""
    achados = {m.group(0).strip() for m in _REGEX_CLIMA.finditer(_normalizar(texto))}
    return sorted(achados)


class ExtratorNoticiasBase:
    """Comportamento comum aos extratores: requisição, filtro, salvamento e saída para LLM."""

    nome = 'EXTRATOR BASE'
    prefixo_arquivo = ''
    pausa_entre_requisicoes = 0.5

    def __init__(self):
        self.noticias = []
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

    # --- a ser implementado por cada fonte -------------------------------------------
    def buscar_noticias(self, max_items: int = 10) -> list:
        raise NotImplementedError

    def _extrair_conteudo(self, url: str) -> str:
        raise NotImplementedError

    # --- utilitários comuns ---------------------------------------------------------
    def _get(self, url: str, timeout: int = 10):
        resp = requests.get(url, headers=self.headers, timeout=timeout)
        if resp.status_code != 200:
            logger.warning('%s: status %s em %s', self.nome, resp.status_code, url)
            return None
        return resp

    def _montar_noticia(self, titulo: str, link: str, data_publicacao: str,
                        palavras_chave: list, fonte: str) -> dict:
        conteudo = self._extrair_conteudo(link) if link else ''
        time.sleep(self.pausa_entre_requisicoes)
        return {
            'titulo': titulo,
            'link': link,
            'conteudo': conteudo,
            'data_publicacao': data_publicacao,
            'data_extracao': datetime.now().isoformat(),
            'caracteres_conteudo': len(conteudo),
            'palavras_chave_detectadas': palavras_chave,
            'fonte': fonte,
        }

    def _safe_filename(self, text: str) -> str:
        base = re.sub(r'[^0-9a-zA-Z\-_]', '_', text)[:80]
        h = hashlib.sha1(text.encode('utf-8')).hexdigest()[:10]
        return f"{self.prefixo_arquivo}{base}_{h}.json"

    def salvar_em_json(self) -> list:
        os.makedirs(PASTA_DADOS, exist_ok=True)
        salvos = []
        for n in self.noticias:
            nome = self._safe_filename(n.get('titulo') or n.get('link') or datetime.now().isoformat())
            caminho = os.path.join(PASTA_DADOS, nome)
            try:
                with open(caminho, 'w', encoding='utf-8') as f:
                    json.dump(n, f, ensure_ascii=False, indent=2)
                salvos.append(caminho)
            except OSError as e:
                logger.warning('Falha ao salvar %s: %s', caminho, e)
        return salvos

    def obter_dados_para_llm(self) -> dict:
        if not self.noticias:
            self.buscar_noticias()

        arquivos = self.salvar_em_json() if self.noticias else []
        return {
            'fonte': self.nome,
            'total_noticias': len(self.noticias),
            'data_extracao': datetime.now().isoformat(),
            'noticias_para_llm': self.noticias,
            'arquivos_salvos': arquivos,
        }

    def _buscar_rss(self, url: str, max_items: int, fonte: str) -> list:
        """Lê um feed RSS e mantém só os itens com termos climáticos no título ou na descrição."""
        resp = self._get(url)
        if resp is None:
            return []

        soup = BeautifulSoup(resp.text, 'xml')
        noticias = []
        for item in soup.find_all('item'):
            if len(noticias) >= max_items:
                break

            def campo(tag):
                el = item.find(tag)
                return el.get_text().strip() if el else ''

            titulo = campo('title')
            descricao = BeautifulSoup(campo('description'), 'html.parser').get_text(' ')
            chaves_titulo = palavras_chave_encontradas(titulo)
            chaves_descricao = palavras_chave_encontradas(descricao)
            if not chaves_titulo and len(chaves_descricao) < MIN_TERMOS_DESCRICAO:
                logger.info('%s: ignorada (fora do tema): %s', self.nome, titulo)
                continue

            # No G1 o GUID costuma trazer a URL completa; o <link> é o fallback.
            link = campo('guid') if campo('guid').startswith('http') else campo('link')
            chaves = sorted(set(chaves_titulo) | set(chaves_descricao))
            noticias.append(self._montar_noticia(titulo, link, campo('pubDate'), chaves, fonte))
        return noticias


class BBCMudancasClimaticas(ExtratorNoticiasBase):
    """Extrator focado nas notícias de clima da BBC Brasil."""

    BBC_URL = 'https://www.bbc.com/portuguese/topics/cr50y580rjxt'
    BBC_RSS_URL = 'https://feeds.bbci.co.uk/portuguese/rss.xml'  # Feed RSS geral da BBC Brasil

    nome = 'EXTRATOR MUDANÇAS CLIMÁTICAS - BBC BRASIL'
    prefixo_arquivo = 'bbc_'

    def _extrair_conteudo(self, url: str) -> str:
        try:
            resp = self._get(url, timeout=15)
            if resp is None:
                return ''
            soup = BeautifulSoup(resp.text, 'html.parser')

            corpo = (soup.find(['article', 'main'])
                     or soup.find('div', class_=lambda c: c and ('story-body' in c or 'article' in c or 'content' in c))
                     or soup.body)
            if not corpo:
                return ''

            ignorar = ('cookies', 'direitos', 'copyright', 'navegação')
            paragrafos = [
                el.get_text().strip()
                for el in corpo.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'figcaption', 'blockquote'])
                if len(el.get_text().strip()) > 10
                and not any(t in el.get_text().lower() for t in ignorar)
            ]
            if not paragrafos:
                paragrafos = [s.strip() for s in corpo.find_all(string=True) if len(s.strip()) > 20]

            return re.sub(r'\s+', ' ', ' '.join(paragrafos)).strip()
        except requests.RequestException as e:
            logger.warning('BBC: erro ao extrair %s: %s', url, e)
            return ''

    def _buscar_na_pagina(self, max_items: int) -> list:
        resp = self._get(self.BBC_URL)
        if resp is None:
            return []
        soup = BeautifulSoup(resp.text, 'html.parser')

        itens = soup.find_all(['article', 'div'], class_=['media', 'gs-o-media', 'gs-c-promo'])
        if not itens and soup.find('main'):
            itens = soup.find('main').find_all('a', href=True)
        if not itens:
            itens = soup.find_all('div', class_=lambda c: c and ('promo' in c.lower() or 'headline' in c.lower()))

        noticias, vistos = [], set()
        for item in itens:
            if len(noticias) >= max_items:
                break

            heading = item.find(['h1', 'h2', 'h3', 'h4'])
            titulo = heading.get_text() if heading else (item.get_text() if item.name == 'a' else '')
            titulo = re.sub(r'\s+', ' ', titulo).strip()
            ancora = item if item.name == 'a' else item.find('a')
            href = ancora.get('href', '') if ancora else ''
            if len(titulo) < 15 or not href:  # descarta paginação ("1", "2"...) e links soltos
                continue

            link = f'https://www.bbc.com{href}' if href.startswith('/') else href
            if link in vistos:
                continue
            vistos.add(link)

            # A página de tópico mistura assuntos: só fica o que tem termo climático no título.
            chaves = palavras_chave_encontradas(titulo)
            if not chaves:
                logger.info('BBC: ignorada (fora do tema): %s', titulo)
                continue

            data_el = item.find('time')
            data_pub = data_el.get('datetime', '') if data_el else ''
            noticias.append(self._montar_noticia(titulo, link, data_pub, chaves, 'BBC Brasil'))
        return noticias

    def buscar_noticias(self, max_items: int = 10) -> list:
        """Busca na página de clima da BBC Brasil; se nada for encontrado, usa o RSS geral."""
        try:
            noticias = self._buscar_na_pagina(max_items)
        except requests.RequestException as e:
            logger.warning('BBC: erro na página de tópico: %s', e)
            noticias = []

        if not noticias:
            logger.info('BBC: nada na página de tópico, tentando o RSS')
            try:
                noticias = self._buscar_rss(self.BBC_RSS_URL, max_items, 'BBC Brasil (RSS)')
            except requests.RequestException as e:
                logger.warning('BBC: erro no RSS: %s', e)
                noticias = []

        self.noticias = noticias
        return noticias


class NoticiasMudancasClimaticas(ExtratorNoticiasBase):
    """Extrator focado no feed RSS do G1 - Meio Ambiente."""

    RSS_URL = 'https://g1.globo.com/rss/g1/meio-ambiente/'

    nome = 'EXTRATOR MUDANÇAS CLIMÁTICAS - G1 RSS'
    pausa_entre_requisicoes = 0.3

    def _extrair_conteudo(self, url: str) -> str:
        try:
            resp = self._get(url)
            if resp is None:
                return ''
            soup = BeautifulSoup(resp.text, 'html.parser')
            paragrafos = [p.get_text().strip() for p in soup.find_all('p') if p.get_text().strip()]
            return re.sub(r'\s+', ' ', ' '.join(paragrafos)).strip()
        except requests.RequestException as e:
            logger.warning('G1: erro ao extrair %s: %s', url, e)
            return ''

    def buscar_noticias(self, max_items: int = 10) -> list:
        """Busca o RSS do G1 Meio Ambiente, mantendo só as notícias sobre clima."""
        try:
            self.noticias = self._buscar_rss(self.RSS_URL, max_items, 'G1 Meio Ambiente')
        except requests.RequestException as e:
            logger.warning('G1: erro no RSS: %s', e)
            self.noticias = []
        return self.noticias
