# Analisador de Logs e Validador de Planilhas (Python)

Projeto de portfólio voltado a automação prática para suporte técnico e dados:
valida arquivos CSV de carga/chamados, resume ocorrências em logs de aplicação e
gera um relatório consolidado para acelerar o diagnóstico.

> Nota: todos os logs, CSVs e métricas deste repositório são fictícios.

## O que este projeto demonstra
- **Validação de CSV:** detecção de campos obrigatórios vazios, formatos inválidos e protocolos duplicados.
- **Análise de logs:** contagem por severidade e identificação de padrões recorrentes.
- **Saída acionável:** resumo no terminal e exportação de relatório em Markdown/JSON.
- **Boas práticas:** biblioteca padrão do Python 3, leitura explícita em UTF-8 e testes automatizados.

## Como executar
```bash
python3 src/analisador.py --csv samples/chamados_exemplo.csv --log samples/aplicacao_exemplo.log --out output/relatorio.md
