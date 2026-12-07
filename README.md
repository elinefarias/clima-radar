# Clima Radar

Coleta, filtra e organiza notícias sobre mudanças climáticas publicadas pelo **G1** e pela **BBC Brasil**.

O Clima Radar busca as matérias mais recentes, descarta as que não tratam do clima, extrai o texto completo de cada uma e salva tudo em JSON. Pela interface web, dá para coletar novas notícias com um clique, buscar por termos, filtrar por fonte e ler as matérias na íntegra.

![Interface do Clima Radar](docs/interface.png)

## Funcionalidades

- **Coleta automática** do feed RSS do G1 Meio Ambiente e da página de clima da BBC Brasil, com o RSS geral da BBC como alternativa
- **Filtro de relevância climática:** só ficam notícias com termos como *clima*, *aquecimento*, *efeito estufa*, *carbono*, *COP*, *desmatamento*, *queimadas* e *calor*
- **Texto completo** de cada matéria, não só o título
- **Interface web** com busca, filtro por fonte, destaque das notícias novas e leitura na íntegra
- **Dados estruturados** em JSON (um arquivo por notícia), prontos para análises futuras
- **API REST** com documentação interativa

## Tecnologias

- **Python** com **FastAPI** e **Uvicorn** (API e servidor)
- **Requests** e **BeautifulSoup** (coleta e leitura de HTML/RSS)
- **HTML, CSS e JavaScript** puros (interface, sem frameworks)

## Como rodar

**1. Prepare o ambiente** (só na primeira vez):

```bash
python -m venv venv

# Windows
venv\Scripts\python.exe -m pip install -r requirements.txt

# Linux / macOS
venv/bin/python -m pip install -r requirements.txt
```

**2. Inicie o servidor:**

```bash
# Windows
venv\Scripts\python.exe main.py

# Linux / macOS
venv/bin/python main.py
```

**3. Abra no navegador:**

- **Interface:** http://localhost:8080/
- **Documentação da API:** http://localhost:8080/docs

Na interface, clique em **Coletar do G1** ou **Coletar da BBC**. Cada coleta leva de 10 a 30 segundos e traz até 10 notícias sobre clima. As novas aparecem destacadas em verde.

Para desligar o servidor, use `Ctrl + C` no terminal.

## Como funciona

```
Fontes (G1 / BBC)  →  Filtro de clima  →  Extração do texto  →  JSON em dados-noticias/  →  Interface / API
```

1. O extrator lê o feed RSS (G1) ou a página de tópico (BBC) e obtém título, link e data de cada notícia.
2. O filtro mantém a notícia se o título tiver algum termo climático, ou se a descrição do RSS tiver pelo menos três termos diferentes.
3. Para cada notícia aprovada, o extrator abre a página e extrai o texto completo.
4. Cada notícia é salva como um arquivo JSON em `dados-noticias/`.

## Endpoints da API

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/` | Interface web |
| `GET` | `/docs` | Documentação interativa |
| `GET` | `/api/noticias/clima` | Coleta notícias do G1 Meio Ambiente |
| `GET` | `/api/noticias/bbc` | Coleta notícias da BBC Brasil |
| `GET` | `/api/noticias/salvas` | Lista as notícias já salvas |

<details>
<summary>Exemplo de notícia salva</summary>

```json
{
  "titulo": "Qual gás do efeito estufa é o maior vilão do clima?",
  "link": "https://g1.globo.com/...",
  "conteudo": "Texto completo da notícia...",
  "data_publicacao": "Mon, 18 Aug 2025 09:42:00 -0000",
  "data_extracao": "2025-08-18T10:00:00",
  "caracteres_conteudo": 4210,
  "palavras_chave_detectadas": ["clim", "efeito estufa"],
  "fonte": "G1 Meio Ambiente"
}
```

</details>

## Estrutura do projeto

```
clima-radar/
├── main.py                     # Inicia o servidor (porta 8080)
├── app.py                      # Inicia o servidor (porta 8000)
├── static/
│   └── index.html              # Interface web
├── controller/
│   ├── interface.py            # Serve a interface em /
│   └── noticias.py             # Rotas da API
├── use_case/
│   └── noticias.py             # Liga as rotas aos extratores
├── entity/
│   └── extrator_noticias.py    # Extratores do G1 e da BBC + filtro de clima
├── dados-noticias/             # Notícias coletadas (um JSON por notícia)
└── docs/
    └── interface.png           # Imagem usada neste README
```

## Próximos passos

- Resumos e panoramas das notícias gerados com inteligência artificial
- Coleta automática em intervalos regulares
- Novas fontes de notícias

## Licença

Distribuído sob a licença Apache 2.0. Veja o arquivo [LICENSE](LICENSE).
