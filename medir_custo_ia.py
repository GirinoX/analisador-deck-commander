#!/usr/bin/env python3
"""
Medição de custo real de IA por análise (Frente C da pesquisa de produto)
=========================================================================
Roda o fluxo real de IA do analisador nos decks da pasta `exemplos/`,
lê o consumo de tokens registrado por `gerenciador_ia` e calcula:

- custo médio / mediano / máximo por análise (US$ e R$);
- quantas análises por mês cabem em cada preço de plano, respeitando
  o teto de custo de IA definido na hipótese H5 (padrão: 20% da receita).

Uso:
    python medir_custo_ia.py                      # todos os decks, fluxo do dossiê (GUI)
    python medir_custo_ia.py --decks 3            # só os 3 primeiros decks
    python medir_custo_ia.py --fluxo ambos        # dossiê + consultoria (CLI)
    python medir_custo_ia.py --somente-relatorio  # recalcula a partir do log_uso_ia.jsonl, sem chamar a API

ATENÇÃO: cada deck faz chamadas reais à API e consome a cota/crédito da chave configurada.
Confira os preços oficiais em https://ai.google.dev/gemini-api/docs/pricing antes de usar os números.
"""

import argparse
import csv
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import analisador_deck  # noqa: E402
import gerenciador_ia  # noqa: E402

PASTA_EXEMPLOS = BASE_DIR / "exemplos"
PASTA_SAIDA = BASE_DIR / "pesquisa_produto"

# Preços padrão (US$ por 1 milhão de tokens) do gemini-3.8-flash, tarifa padrão.
# Valores de referência coletados em nov/2026 (tarifa promocional até 31/12/2026);
# confirme na página oficial e ajuste pelos argumentos --preco-entrada / --preco-saida.
PRECO_ENTRADA_PADRAO = 0.75
PRECO_SAIDA_PADRAO = 3.75   # tokens de raciocínio (thinking) são cobrados como saída
CAMBIO_PADRAO = 5.50        # R$ por US$, premissa ajustável
TETO_CUSTO_IA = 0.20        # H5: custo de IA <= 20% da receita por usuário pagante
PRECOS_PLANO_BRL = [5, 10, 15, 20]


def custo_usd(reg: dict, preco_in: float, preco_out: float) -> float:
    entrada = reg.get("tokens_entrada", 0)
    saida = reg.get("tokens_saida", 0) + reg.get("tokens_raciocinio", 0)
    return (entrada * preco_in + saida * preco_out) / 1_000_000


def executar_medicao(qtd_decks: int, fluxo: str) -> list:
    decks = sorted(PASTA_EXEMPLOS.glob("*.txt"))
    if qtd_decks:
        decks = decks[:qtd_decks]
    if not decks:
        print(f"Nenhum deck encontrado em {PASTA_EXEMPLOS}")
        return []

    registros = []
    for i, caminho in enumerate(decks, 1):
        print(f"\n[{i}/{len(decks)}] {caminho.name}")
        try:
            cartas, cmd, _side = analisador_deck.carregar_decklist(caminho)
            resultado = analisador_deck.analisar_deck(cartas, cmd, cotar_precos=False)
        except Exception as e:
            print(f"  [Erro na análise determinística] {e}")
            continue

        cfg_local = gerenciador_ia.carregar_config_ia()
        # Ignora chaves OAuth expiradas (AQ.*) na medição em lote para evitar espera de timeout
        cfg_local["gemini_api_keys"] = [k for k in cfg_local.get("gemini_api_keys", []) if k.startswith("AIza")]

        etapas = []
        if fluxo in ("dossie", "ambos"):
            etapas.append(("dossie", lambda: analisador_deck.aprimorar_deck_com_ia(resultado, cfg_ia=cfg_local)))
        if fluxo in ("consultoria", "ambos"):
            etapas.append(("consultoria", lambda: analisador_deck.consultar_ia_otimizacao(resultado, caminho.name)))

        for nome_etapa, executar in etapas:
            gerenciador_ia.ULTIMO_USO.clear()
            try:
                executar()
            except Exception as e:
                print(f"  [Falha na IA - {nome_etapa}] {str(e)[:120]}")
                continue
            if not gerenciador_ia.ULTIMO_USO:
                print(f"  [Sem telemetria - {nome_etapa}] a chamada não retornou uso de tokens")
                continue
            reg = dict(gerenciador_ia.ULTIMO_USO)
            reg["deck"] = caminho.stem
            reg["etapa"] = nome_etapa
            registros.append(reg)
            print(f"  {nome_etapa}: entrada={reg['tokens_entrada']} saída={reg['tokens_saida']} "
                  f"raciocínio={reg['tokens_raciocinio']} · {reg['latencia_s']}s · {reg['modelo']}")
    return registros


def carregar_log() -> list:
    if not gerenciador_ia.ARQUIVO_LOG_USO_IA.exists():
        return []
    regs = []
    with open(gerenciador_ia.ARQUIVO_LOG_USO_IA, encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if linha:
                reg = json.loads(linha)
                reg.setdefault("deck", "-")
                reg.setdefault("etapa", reg.get("acao", "-"))
                regs.append(reg)
    return regs


def gerar_relatorio(registros: list, preco_in: float, preco_out: float, cambio: float, teto: float):
    PASTA_SAIDA.mkdir(exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")

    for r in registros:
        r["custo_usd"] = round(custo_usd(r, preco_in, preco_out), 6)
        r["custo_brl"] = round(r["custo_usd"] * cambio, 4)

    caminho_csv = PASTA_SAIDA / f"custo_ia_{carimbo}.csv"
    campos = ["deck", "etapa", "provedor", "modelo", "tokens_entrada", "tokens_saida",
              "tokens_raciocinio", "tokens_total", "latencia_s", "custo_usd", "custo_brl"]
    with open(caminho_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(registros)

    linhas = [
        f"# Custo real de IA por análise · {datetime.now():%d/%m/%Y %H:%M}",
        "",
        f"Premissas: entrada US\\$ {preco_in}/1M tokens · saída + raciocínio US\\$ {preco_out}/1M tokens · "
        f"câmbio R\\$ {cambio:.2f} · teto de custo de IA {teto:.0%} da receita (H5).",
        "",
        "> Confira os preços na página oficial de preços da Gemini API antes de usar estes números em decisões.",
        "",
    ]

    for etapa in sorted({r["etapa"] for r in registros}):
        regs = [r for r in registros if r["etapa"] == etapa]
        custos = [r["custo_brl"] for r in regs]
        medio = statistics.mean(custos)
        linhas += [
            f"## Fluxo: {etapa} ({len(regs)} análises)",
            "",
            "| Métrica | Valor |",
            "| :--- | ---: |",
            f"| Tokens de entrada (média) | {statistics.mean(r['tokens_entrada'] for r in regs):,.0f} |",
            f"| Tokens de saída (média) | {statistics.mean(r['tokens_saida'] for r in regs):,.0f} |",
            f"| Tokens de raciocínio (média) | {statistics.mean(r['tokens_raciocinio'] for r in regs):,.0f} |",
            f"| Latência média | {statistics.mean(r['latencia_s'] for r in regs):.1f} s |",
            f"| **Custo médio por análise** | **R\\$ {medio:.4f}** (US\\$ {medio / cambio:.5f}) |",
            f"| Custo mediano | R\\$ {statistics.median(custos):.4f} |",
            f"| Custo máximo | R\\$ {max(custos):.4f} |",
            "",
            f"**Quantas análises por assinante/mês cabem no teto de {teto:.0%}:**",
            "",
            "| Preço do plano | Orçamento de IA | Análises/mês (custo médio) | Análises/mês (pior caso) |",
            "| :--- | ---: | ---: | ---: |",
        ]
        for preco in PRECOS_PLANO_BRL:
            orcamento = preco * teto
            linhas.append(
                f"| R\\$ {preco}/mês | R\\$ {orcamento:.2f} | {orcamento / medio:,.0f} | {orcamento / max(custos):,.0f} |"
            )
        linhas.append("")

    linhas += [
        "> Observação: o preço do plano ainda sofre impostos e taxas de pagamento (Pix, cartão, loja de apps).",
        "> O orçamento de IA acima é calculado sobre o valor bruto.",
        "",
        f"Dados brutos: `{caminho_csv.name}`",
    ]

    caminho_md = PASTA_SAIDA / f"custo_ia_{carimbo}.md"
    caminho_md.write_text("\n".join(linhas), encoding="utf-8")
    print(f"\nRelatório salvo em: {caminho_md}")
    print(f"CSV salvo em: {caminho_csv}")


def main():
    p = argparse.ArgumentParser(description="Mede o custo real de IA por análise de deck.")
    p.add_argument("--decks", type=int, default=0, help="Quantidade de decks (0 = todos da pasta exemplos)")
    p.add_argument("--fluxo", choices=["dossie", "consultoria", "ambos"], default="dossie")
    p.add_argument("--preco-entrada", type=float, default=PRECO_ENTRADA_PADRAO, help="US$ por 1M tokens de entrada")
    p.add_argument("--preco-saida", type=float, default=PRECO_SAIDA_PADRAO, help="US$ por 1M tokens de saída")
    p.add_argument("--cambio", type=float, default=CAMBIO_PADRAO, help="R$ por US$")
    p.add_argument("--teto", type=float, default=TETO_CUSTO_IA, help="Fração máxima da receita para IA")
    p.add_argument("--somente-relatorio", action="store_true", help="Não chama a API; usa o log_uso_ia.jsonl")
    a = p.parse_args()

    registros = carregar_log() if a.somente_relatorio else executar_medicao(a.decks, a.fluxo)
    if not registros:
        print("\nNenhum consumo registrado. Verifique a chave de API e a conexão.")
        sys.exit(1)
    gerar_relatorio(registros, a.preco_entrada, a.preco_saida, a.cambio, a.teto)


if __name__ == "__main__":
    main()
