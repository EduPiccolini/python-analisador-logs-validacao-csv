#!/usr/bin/env python3
"""Analisador de logs e validador de CSVs operacionais para suporte e dados."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

COLUNAS_OBRIGATORIAS = [
    "chamado_id",
    "protocolo_externo",
    "status",
    "data_abertura",
]
STATUS_VALIDOS = {"ABERTO", "EM_ANALISE", "RESOLVIDO", "FECHADO"}
PADRAO_NIVEL_LOG = re.compile(r"\b(CRITICAL|ERROR|WARN|WARNING|INFO)\b", re.IGNORECASE)


def ler_texto_utf8(caminho: Path) -> list[str]:
    """Lê um arquivo texto em UTF-8 (com fallback seguro para BOM)."""
    conteudo = caminho.read_text(encoding="utf-8-sig")
    return conteudo.splitlines()


def validar_csv(caminho_csv: Path) -> dict[str, Any]:
    """Valida colunas obrigatórias, campos vazios, status e protocolos duplicados."""
    with caminho_csv.open("r", encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        colunas_encontradas = leitor.fieldnames or []

        colunas_faltantes = [
            col for col in COLUNAS_OBRIGATORIAS if col not in colunas_encontradas
        ]
        if colunas_faltantes:
            return {
                "arquivo": str(caminho_csv),
                "total_linhas": 0,
                "colunas_faltantes": colunas_faltantes,
                "problemas": [],
                "duplicidades_protocolo": {},
            }

        problemas: list[dict[str, Any]] = []
        contador_protocolos: Counter[str] = Counter()
        total_linhas = 0

        for numero_linha, linha in enumerate(leitor, start=2):
            total_linhas += 1

            # Linha completamente vazia
            if not any((valor or "").strip() for valor in linha.values()):
                problemas.append(
                    {
                        "linha": numero_linha,
                        "tipo": "LINHA_VAZIA",
                        "detalhe": "Linha sem conteúdo útil.",
                    }
                )
                continue

            protocolo = (linha.get("protocolo_externo") or "").strip()
            status = (linha.get("status") or "").strip().upper()
            data_abertura = (linha.get("data_abertura") or "").strip()
            chamado_id = (linha.get("chamado_id") or "").strip()

            if not chamado_id:
                problemas.append(
                    {
                        "linha": numero_linha,
                        "tipo": "CAMPO_OBRIGATORIO_VAZIO",
                        "detalhe": "chamado_id ausente.",
                    }
                )

            if not protocolo:
                problemas.append(
                    {
                        "linha": numero_linha,
                        "tipo": "CAMPO_OBRIGATORIO_VAZIO",
                        "detalhe": "protocolo_externo ausente.",
                    }
                )
            else:
                contador_protocolos[protocolo] += 1

            if status not in STATUS_VALIDOS:
                problemas.append(
                    {
                        "linha": numero_linha,
                        "tipo": "STATUS_INVALIDO",
                        "detalhe": f"Status '{status}' fora do padrão permitido.",
                    }
                )

            if not _data_valida(data_abertura):
                problemas.append(
                    {
                        "linha": numero_linha,
                        "tipo": "DATA_INVALIDA",
                        "detalhe": f"Data de abertura inválida: '{data_abertura}'.",
                    }
                )

        duplicidades = {
            proto: qtd
            for proto, qtd in contador_protocolos.items()
            if qtd > 1
        }

        return {
            "arquivo": str(caminho_csv),
            "total_linhas": total_linhas,
            "colunas_faltantes": [],
            "problemas": problemas,
            "duplicidades_protocolo": duplicidades,
        }


def _data_valida(valor: str) -> bool:
    """Aceita formatos ISO comuns (YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS)."""
    if not valor:
        return False
    for formato in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            datetime.strptime(valor, formato)
            return True
        except ValueError:
            continue
    return False


def analisar_log(caminho_log: Path) -> dict[str, Any]:
    """Conta níveis de severidade e agrupa mensagens recorrentes de erro/alerta."""
    linhas = ler_texto_utf8(caminho_log)
    niveis: Counter[str] = Counter()
    mensagens_criticas: Counter[str] = Counter()

    for linha in linhas:
        texto = linha.strip()
        if not texto:
            continue

        match = PADRAO_NIVEL_LOG.search(texto)
        nivel = match.group(1).upper() if match else "OUTROS"
        if nivel == "WARNING":
            nivel = "WARN"
        niveis[nivel] += 1

        if nivel in {"ERROR", "CRITICAL", "WARN"}:
            # Normaliza timestamps e IDs numéricos para agrupar padrões
            chave = re.sub(r"\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}", "<TS>", texto)
            chave = re.sub(r"\b\d+\b", "<ID>", chave)
            mensagens_criticas[chave] += 1

    return {
        "arquivo": str(caminho_log),
        "total_linhas": len(linhas),
        "niveis": dict(niveis),
        "top_ocorrencias": mensagens_criticas.most_common(5),
    }


def gerar_relatorio_markdown(
    resultado_csv: dict[str, Any] | None,
    resultado_log: dict[str, Any] | None,
) -> str:
    """Monta um relatório resumido em Markdown para anexar em chamados."""
    gerado_em = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    partes = [
        "# Relatório de Diagnóstico (Suporte & Dados)",
        f"- Gerado em: `{gerado_em}`",
        "",
    ]

    if resultado_csv is not None:
        partes.extend(
            [
                "## Validação de CSV",
                f"- Arquivo: `{resultado_csv['arquivo']}`",
                f"- Linhas avaliadas: `{resultado_csv['total_linhas']}`",
                f"- Colunas faltantes: `{resultado_csv['colunas_faltantes'] or 'Nenhuma'}`",
                f"- Duplicidades de protocolo: `{resultado_csv['duplicidades_protocolo'] or 'Nenhuma'}`",
                f"- Inconsistências encontradas: `{len(resultado_csv['problemas'])}`",
            ]
        )
        for item in resultado_csv["problemas"]:
            partes.append(
                f"  - Linha {item['linha']} (`{item['tipo']}`): {item['detalhe']}"
            )
        partes.append("")

    if resultado_log is not None:
        partes.extend(
            [
                "## Análise de Logs",
                f"- Arquivo: `{resultado_log['arquivo']}`",
                f"- Total de linhas: `{resultado_log['total_linhas']}`",
                f"- Contagem por nível: `{resultado_log['niveis']}`",
                "- Principais padrões recorrentes:",
            ]
        )
        if resultado_log["top_ocorrencias"]:
            for mensagem, qtd in resultado_log["top_ocorrencias"]:
                partes.append(f"  - `{qtd}x` — {mensagem}")
        else:
            partes.append("  - Nenhuma ocorrência crítica/alerta identificada.")
        partes.append("")

    return "\n".join(partes).strip() + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Valida CSVs operacionais e analisa logs em UTF-8."
    )
    parser.add_argument("--csv", type=Path, help="Caminho para o arquivo CSV.")
    parser.add_argument("--log", type=Path, help="Caminho para o arquivo .log.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("output/relatorio.md"),
        help="Caminho de saída do relatório (.md ou .json).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.csv and not args.log:
        raise SystemExit("Informe ao menos --csv ou --log.")

    res_csv = validar_csv(args.csv) if args.csv else None
    res_log = analisar_log(args.log) if args.log else None

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.suffix.lower() == ".json":
        payload = {"csv": res_csv, "log": res_log}
        args.out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    else:
        relatorio = gerar_relatorio_markdown(res_csv, res_log)
        args.out.write_text(relatorio, encoding="utf-8")
        print(relatorio)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
