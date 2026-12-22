from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parent.parent
SRC_DIR = RAIZ_REPO / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from analisador import analisar_log, gerar_relatorio_markdown, validar_csv  # noqa: E402


class TestAnalisador(unittest.TestCase):
    def test_validar_csv_detecta_inconsistencias_e_duplicidades(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "chamados.csv"
            csv_path.write_text(
                "\n".join(
                    [
                        "chamado_id,protocolo_externo,status,data_abertura",
                        "101,EXT-9001,FECHADO,2026-12-10 09:00:00",
                        "102,EXT-9001,ABERTO,2026-12-10 09:05:00",
                        "103,,EM_ANALISE,2026-12-11 10:00:00",
                        "104,EXT-9004,INVALIDO,data-ruim",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            resultado = validar_csv(csv_path)

            self.assertEqual(resultado["total_linhas"], 4)
            self.assertEqual(resultado["colunas_faltantes"], [])
            self.assertEqual(resultado["duplicidades_protocolo"], {"EXT-9001": 2})

            tipos = {item["tipo"] for item in resultado["problemas"]}
            self.assertIn("CAMPO_OBRIGATORIO_VAZIO", tipos)
            self.assertIn("STATUS_INVALIDO", tipos)
            self.assertIn("DATA_INVALIDA", tipos)

    def test_validar_csv_colunas_faltantes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "invalido.csv"
            csv_path.write_text("chamado_id,status\n1,ABERTO\n", encoding="utf-8")

            resultado = validar_csv(csv_path)

            self.assertEqual(resultado["total_linhas"], 0)
            self.assertIn("protocolo_externo", resultado["colunas_faltantes"])
            self.assertIn("data_abertura", resultado["colunas_faltantes"])

    def test_analisar_log_agrupa_niveis_e_padroes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "app.log"
            log_path.write_text(
                "\n".join(
                    [
                        "2026-12-10 09:00:01 INFO Inicio",
                        "2026-12-10 09:15:10 ERROR Falha no lote 100",
                        "2026-12-10 09:18:02 ERROR Falha no lote 200",
                        "2026-12-10 09:20:00 WARNING Fila lenta",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            resultado = analisar_log(log_path)

            self.assertEqual(resultado["total_linhas"], 4)
            self.assertEqual(resultado["niveis"]["INFO"], 1)
            self.assertEqual(resultado["niveis"]["ERROR"], 2)
            self.assertEqual(resultado["niveis"]["WARN"], 1)
            self.assertTrue(any(qtd == 2 for _, qtd in resultado["top_ocorrencias"]))

    def test_cli_gera_relatorios_md_e_json(self) -> None:
        csv_exemplo = RAIZ_REPO / "samples" / "chamados_exemplo.csv"
        log_exemplo = RAIZ_REPO / "samples" / "aplicacao_exemplo.log"

        with tempfile.TemporaryDirectory() as tmp:
            out_md = Path(tmp) / "relatorio.md"
            out_json = Path(tmp) / "relatorio.json"

            proc_md = subprocess.run(
                [
                    sys.executable,
                    str(SRC_DIR / "analisador.py"),
                    "--csv",
                    str(csv_exemplo),
                    "--log",
                    str(log_exemplo),
                    "--out",
                    str(out_md),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_md.returncode, 0, msg=proc_md.stderr)
            self.assertTrue(out_md.exists())
            conteudo_md = out_md.read_text(encoding="utf-8")
            self.assertIn("Validação de CSV", conteudo_md)
            self.assertIn("Análise de Logs", conteudo_md)

            proc_json = subprocess.run(
                [
                    sys.executable,
                    str(SRC_DIR / "analisador.py"),
                    "--csv",
                    str(csv_exemplo),
                    "--out",
                    str(out_json),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_json.returncode, 0, msg=proc_json.stderr)
            dados = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(dados["csv"]["total_linhas"], 6)
            self.assertIsNone(dados["log"])

    def test_gerar_relatorio_markdown_vazio(self) -> None:
        md = gerar_relatorio_markdown(None, None)
        self.assertIn("Relatório de Diagnóstico", md)


if __name__ == "__main__":
    unittest.main()
