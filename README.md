# DocFlow

[Português](#português) · [English](#english) · [Arquitetura](#architecture--arquitetura) · [Limitações](#limitations--limitações) · [CI](https://github.com/Rafaelvsmarques/docflow/actions)

**Automação documental local e revisão humana | Local document processing and human review**

> MVP demonstrativo / Demonstration MVP — use only synthetic or authorized test data.

## Português

DocFlow explora um problema empresarial: como transformar arquivos recebidos por uma equipe administrativa em registros estruturados, sem permitir exportação automática de dados ainda não conferidos? A aplicação recebe documentos, extrai campos por regras, sugere uma categoria, identifica campos inválidos ou ausentes e disponibiliza uma fila para revisão humana. O exportador CSV inclui somente os registros aprovados.

**O que funciona nesta versão**

- Recebimento de TXT, MD e CSV UTF-8; PDF textual com Poppler e imagem PNG/JPEG com Tesseract quando instalados.
- Hash SHA-256 do arquivo recebido, categoria sugerida, prévia de texto, status, classificação editável e validação de campos.
- Fatura, contrato, recibo e outros; datas, valores decimais e moedas BRL/USD/EUR.
- Revisão com aprovação, rejeição justificada ou rascunho; controle otimista de revisão e histórico persistido em SQLite.
- Exportação CSV com proteção básica contra fórmulas, indicadores de fila e média de tempo de extração local.
- API JSON e interface responsiva em inglês. Nenhum serviço de IA ou rede externo é necessário.

**Executar (Windows, Linux ou macOS)**

Python 3.11+ recomendado. O núcleo usa apenas a biblioteca padrão.

```bash
python -m docflow.server --db docflow.sqlite3 --port 8765
```

Abra http://127.0.0.1:8765. Envie os arquivos de `examples/`. A fatura preenchida pode ser aprovada imediatamente; o recibo incompleto requer uma data. O CSV pode ser obtido no botão **Export approved CSV**. Interrompa com Ctrl+C; os registros permanecem no arquivo SQLite.

Para PDF com texto, instale Poppler (`pdftotext`) no PATH. Para OCR, instale Tesseract (`tesseract` com idioma eng). Sem os utilitários, a aplicação informa que o processamento daquele formato não está disponível; TXT/MD/CSV continuam funcionando.

**Verificar**

```bash
python -m unittest discover -s tests -v
python -m compileall -q docflow
```

Os testes PDF/OCR são opcionais: o teste de OCR também usa Pillow para gerar uma imagem fictícia, não para o funcionamento da aplicação. Se instalado, `node --check docflow/web/app.js` valida a sintaxe JavaScript. Consulte [TEST_RESULTS.md](TEST_RESULTS.md) para a execução real.

## English

DocFlow is a portfolio prototype for an administrative operations team: receive documents, extract structured fields, suggest a category, validate values and request human review. Only approved data can be exported. The local, deterministic extraction baseline does **not** require a paid model, remote API or account.

Start the server with Python 3.11+:

```bash
python -m docflow.server --db docflow.sqlite3 --port 8765
```

Open http://127.0.0.1:8765. Upload a synthetic example from `examples/`, review its fields, approve it and download the resulting CSV. Optional Poppler and Tesseract on PATH enable text PDF and image OCR respectively. Use `python -m unittest discover -s tests -v` to reproduce the automated checks.

## Architecture / Arquitetura

```mermaid
flowchart LR
  A[Documento de teste] --> B[Extração local]
  B --> C[Regras e validação]
  C --> D[Fila de revisão humana]
  D --> F[(SQLite e histórico)]
  F -->|Somente aprovados| E[CSV]
```



```mermaid
flowchart LR
    Web[Browser review workspace] -->|Local JSON HTTP| Server[Python HTTP server]
    Server --> Extract[Bounded rule-based extraction]
    Extract --> Helpers[Optional Poppler / Tesseract]
    Server --> Review[Validation and human decision]
    Review --> SQLite[(SQLite documents / events)]
    SQLite -->|Approved only| CSV[CSV export]
```

The source is organized as `extract.py` (classification, validation, parsing), `store.py` (transactional persistence), `server.py` (local HTTP routes) and `web/` (browser interface). See [architecture and decisions](docs/ARCHITECTURE.md), [API reference](docs/API.md), [security and risk model](SECURITY.md), [business case](docs/BUSINESS_CASE.md) and [roadmap](docs/ROADMAP.md).

## Limitations / Limitações

- **Not AI in production.** Classification is based on transparent keyword and field rules. It is not an LLM, semantic classifier or universal invoice parser. OCR via Tesseract is optional, English-language, and has no claimed accuracy benchmark.
- PDF extraction covers the first ten pages; image-only PDFs require conversion to images externally. Input size is limited to 2 MiB, extraction to 40,000 characters and stored preview to 4,000 characters.
- Single-user local demonstration, **no login or user-specific authorization**, no encrypted storage, retention protocol or tamper-proof audit. Do not use for confidential or regulated production documents.
- Supported only on the loopback interface by default. Container option is for a loopback-published host port. Docker configuration and remote CI are supplied but not claimed as tested.
- No original stored file, only hash and extracted metadata/preview; hash does not make this a chain-of-custody system.
- Queue displays latest 500 entries; no production pagination, concurrent job queue, malware scanner or resource sandbox.

## Responsible development / Desenvolvimento responsável

Developed with AI assistance; see [AI_USAGE.md](AI_USAGE.md). Learn and reproduce implementation decisions using [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md). License: MIT. No real customer, legal or judicial documents are used or included.

**Evolução aberta / Open enhancement:** [isolamento de parsers e OCR — issue #1](https://github.com/Rafaelvsmarques/docflow/issues/1). Não considere o laboratório apto a processar documentos não confiáveis em produção.

### Limites de execução de parsers

A extração por utilitário externo agora limita leitura de stdout, descarta stderr, mantém timeout e aplica limites de CPU, memória, arquivo e descritores em Linux. `python test_parser_limits.py` — 4 testes locais aprovados, incluindo OCR real de imagem sintética com Tesseract. Os limites Linux não constituem sandbox, nem isolam rede ou filesystem do processo; outros sistemas têm apenas timeout/saída limitada. Autenticação, isolamento mais forte, revisão de formatos/duplicatas e E2E Docker continuam na issue #1.
