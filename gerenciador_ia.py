#!/usr/bin/env python3
"""
Gerenciador Multi-IA com Cascata de Contingência e Fallback
===========================================================
Implementa a mesma esteira robusta do projeto assistente_de_video:
1. Tenta modelos do Google Gemini em cascata de prioridade (3.8 -> 3.7 -> 3.6 -> 3.5).
2. Se atingir limite de cota/tokens (erro 429), alterna automaticamente para a próxima chave Gemini.
3. Se todas as chaves/modelos Gemini esgotarem, ativa provedores secundários compatíveis com OpenAI:
   - Groq (Llama 3.3 70B Versatile - gratuito e ultrarrápido)
   - OpenRouter (Llama 3.3 70B Instruct / Free)
   - DeepSeek (deepseek-chat)
   - OpenAI (gpt-4o-mini)
"""

import os
import sys
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR = get_base_dir()
ARQUIVO_CONFIG_IA = BASE_DIR / "config_ia.json"
ARQUIVO_CONFIG_IA_ALT = BASE_DIR.parent / "assistente_de_video" / "config_ia.json"
ARQUIVO_LOG_USO_IA = BASE_DIR / "log_uso_ia.jsonl"

# Telemetria de uso (Frente C da pesquisa de produto): preenchida a cada chamada bem-sucedida
ULTIMO_USO = {}


def _int_seguro(valor) -> int:
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0


def _extrair_uso_interactions(interaction) -> dict:
    uso = getattr(interaction, "usage", None)
    if uso is None:
        return {}
    return {
        "tokens_entrada": _int_seguro(getattr(uso, "total_input_tokens", 0)),
        "tokens_saida": _int_seguro(getattr(uso, "total_output_tokens", 0)),
        "tokens_raciocinio": _int_seguro(getattr(uso, "total_thought_tokens", 0)),
        "tokens_cache": _int_seguro(getattr(uso, "total_cached_tokens", 0)),
        "tokens_total": _int_seguro(getattr(uso, "total_tokens", 0)),
    }


def _extrair_uso_generate_content(resp) -> dict:
    uso = getattr(resp, "usage_metadata", None)
    if uso is None:
        return {}
    return {
        "tokens_entrada": _int_seguro(getattr(uso, "prompt_token_count", 0)),
        "tokens_saida": _int_seguro(getattr(uso, "candidates_token_count", 0)),
        "tokens_raciocinio": _int_seguro(getattr(uso, "thoughts_token_count", 0)),
        "tokens_cache": _int_seguro(getattr(uso, "cached_content_token_count", 0)),
        "tokens_total": _int_seguro(getattr(uso, "total_token_count", 0)),
    }


def registrar_uso_ia(provedor: str, modelo: str, acao: str, uso: dict, latencia_s: float,
                     caracteres_prompt: int, caracteres_resposta: int):
    """Acrescenta uma linha no log_uso_ia.jsonl para medir custo real por análise."""
    registro = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "provedor": provedor,
        "modelo": modelo,
        "acao": acao,
        "latencia_s": round(latencia_s, 2),
        "caracteres_prompt": caracteres_prompt,
        "caracteres_resposta": caracteres_resposta,
        **{k: uso.get(k, 0) for k in ("tokens_entrada", "tokens_saida", "tokens_raciocinio", "tokens_cache", "tokens_total")},
    }
    ULTIMO_USO.clear()
    ULTIMO_USO.update(registro)
    try:
        with open(ARQUIVO_LOG_USO_IA, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[Aviso] Falha ao registrar uso de IA: {e}")

CONFIG_PADRAO = {
    "gemini_api_keys": [],
    "gemini_modelos_prioridade": [
        "gemini-3.8-flash",
        "gemini-3.7-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash"
    ],
    "provedores_secundarios": {
        "groq": {
            "ativo": False,
            "api_key": "",
            "modelo": "llama-3.3-70b-versatile",
            "base_url": "https://api.groq.com/openai/v1"
        },
        "openrouter": {
            "ativo": False,
            "api_key": "",
            "modelo": "meta-llama/llama-3.3-70b-instruct:free",
            "base_url": "https://openrouter.ai/api/v1"
        },
        "deepseek": {
            "ativo": False,
            "api_key": "",
            "modelo": "deepseek-chat",
            "base_url": "https://api.deepseek.com"
        },
        "openai": {
            "ativo": False,
            "api_key": "",
            "modelo": "gpt-4o-mini",
            "base_url": "https://api.openai.com/v1"
        }
    }
}


def carregar_config_ia() -> dict:
    """Carrega as configurações locais e mescla provedores ativos do assistente_de_video se disponíveis."""
    cfg = json.loads(json.dumps(CONFIG_PADRAO))
    for caminho in [ARQUIVO_CONFIG_IA_ALT, ARQUIVO_CONFIG_IA]:
        if caminho.exists():
            try:
                with open(caminho, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    if dados.get("gemini_api_keys"):
                        cfg["gemini_api_keys"] = dados["gemini_api_keys"]
                    if dados.get("gemini_modelos_prioridade"):
                        cfg["gemini_modelos_prioridade"] = dados["gemini_modelos_prioridade"]
                    if "provedores_secundarios" in dados:
                        for k, v in dados["provedores_secundarios"].items():
                            if k in cfg["provedores_secundarios"]:
                                # Só sobrescreve api_key se não for vazia
                                for subk, subv in v.items():
                                    if subk == "api_key" and not subv and cfg["provedores_secundarios"][k].get("api_key"):
                                        continue
                                    cfg["provedores_secundarios"][k][subk] = subv
                            else:
                                cfg["provedores_secundarios"][k] = v
            except Exception:
                pass
    return cfg


def salvar_config_ia(cfg: dict):
    """Salva a configuração atualizada no config_ia.json local."""
    try:
        with open(ARQUIVO_CONFIG_IA, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Aviso] Falha ao salvar config_ia.json: {e}")


def chamar_gemini(api_key: str, modelo: str, prompt: str) -> str:
    """Chama a API do Google Gemini via SDK google-genai com timeout explícito."""
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20000))
    ULTIMO_USO_CHAMADA.clear()
    # 1. Tenta via Interactions API (recomendado para Gemini 3.x)
    if hasattr(client, "interactions"):
        try:
            interaction = client.interactions.create(
                model=modelo,
                input=prompt
            )
            texto = ""
            if hasattr(interaction, "output_text") and interaction.output_text:
                texto = interaction.output_text.strip()
            elif hasattr(interaction, "text") and interaction.text:
                texto = interaction.text.strip()
            if texto:
                ULTIMO_USO_CHAMADA.update(_extrair_uso_interactions(interaction))
                return texto
        except Exception:
            pass

    # 2. Fallback para models.generate_content
    try:
        resp = client.models.generate_content(
            model=modelo,
            contents=prompt
        )
        if hasattr(resp, "text") and resp.text:
            ULTIMO_USO_CHAMADA.update(_extrair_uso_generate_content(resp))
            return resp.text.strip()
    except Exception:
        raise
    return ""


ULTIMO_USO_CHAMADA = {}


def chamar_provedor_compativel_openai(base_url: str, api_key: str, modelo: str, prompt: str, timeout: int = 45) -> str:
    """Executa requisição HTTP direta para Groq, OpenRouter, DeepSeek ou OpenAI."""
    corpo = json.dumps({
        "model": modelo,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7
    }).encode("utf-8")

    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "CommanderDeckAnalyzer/2.0"
    }

    req = urllib.request.Request(url, data=corpo, headers=headers)
    ULTIMO_USO_CHAMADA.clear()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
        uso = dados.get("usage") or {}
        ULTIMO_USO_CHAMADA.update({
            "tokens_entrada": _int_seguro(uso.get("prompt_tokens")),
            "tokens_saida": _int_seguro(uso.get("completion_tokens")),
            "tokens_total": _int_seguro(uso.get("total_tokens")),
        })
        return dados["choices"][0]["message"]["content"].strip()


def gerar_conteudo_ia(
    prompt: str,
    descricao_acao: str = "análise estratégica",
    callback_status=None,
    cfg_ia: dict = None,
    **kwargs
) -> tuple[str, str]:
    """
    Orquestrador de IA com fallback automático:
    1. Cascata de modelos Gemini.
    2. Rotação entre chaves Gemini registradas.
    3. Cascata de provedores secundários (Groq, OpenRouter, DeepSeek, OpenAI).
    Retorna tupla: (texto_resposta, nome_modelo_usado).
    """
    config = cfg_ia or carregar_config_ia()
    keys_gemini = config.get("gemini_api_keys", [])
    modelos_gemini = config.get("gemini_modelos_prioridade", [])
    provedores_secundarios = config.get("provedores_secundarios", {})

    erros_acumulados = []

    def avisar(msg: str):
        print(f"  -> {msg}", flush=True)
        if callback_status:
            callback_status(msg)

    # 1 & 2. GOOGLE GEMINI (CHAVES E MODELOS)
    for idx_key, key in enumerate(keys_gemini, 1):
        if not key or not key.strip():
            continue

        tag_chave = f"Chave {idx_key}/{len(keys_gemini)}" if len(keys_gemini) > 1 else "Chave Principal"

        for modelo in modelos_gemini:
            try:
                avisar(f"Consultando Google Gemini: {modelo} ({tag_chave})...")
                t0 = time.perf_counter()
                resposta = chamar_gemini(key, modelo, prompt)
                if resposta:
                    registrar_uso_ia("gemini", modelo, descricao_acao, ULTIMO_USO_CHAMADA,
                                     time.perf_counter() - t0, len(prompt), len(resposta))
                    avisar(f"[OK] Análise gerada com sucesso via Gemini ({modelo})!")
                    return resposta, f"Google Gemini ({modelo})"
            except Exception as e:
                msg_erro = str(e)
                if "429" in msg_erro or "quota" in msg_erro.lower() or "limit" in msg_erro.lower():
                    avisar(f"[429 - Limite de cota atingido em {modelo}] Alternando para próximo modelo...")
                elif "404" in msg_erro:
                    avisar(f"[404 - Modelo {modelo} indisponível] Alternando...")
                else:
                    avisar(f"[Falha em {modelo}: {msg_erro[:60]}...] Alternando...")
                erros_acumulados.append(f"Gemini {modelo} ({tag_chave}): {msg_erro[:80]}")

    # 3. PROVEDORES SECUNDÁRIOS DE CONTINGÊNCIA
    for nome_prov, dados_prov in provedores_secundarios.items():
        ativo = dados_prov.get("ativo", False)
        api_key = dados_prov.get("api_key", "").strip()
        modelo = dados_prov.get("modelo", "")
        base_url = dados_prov.get("base_url", "")

        # Se tiver chave configurada, tenta mesmo que flag 'ativo' não esteja explícita
        if (ativo or api_key) and api_key and base_url and modelo:
            try:
                avisar(f"Alternando para IA Secundária de Contingência: {nome_prov.upper()} ({modelo})...")
                t0 = time.perf_counter()
                resposta = chamar_provedor_compativel_openai(base_url, api_key, modelo, prompt)
                if resposta:
                    registrar_uso_ia(nome_prov, modelo, descricao_acao, ULTIMO_USO_CHAMADA,
                                     time.perf_counter() - t0, len(prompt), len(resposta))
                    avisar(f"[OK] Análise gerada com sucesso via {nome_prov.upper()} ({modelo})!")
                    return resposta, f"{nome_prov.upper()} ({modelo})"
            except Exception as e:
                avisar(f"[Erro no provedor {nome_prov.upper()}: {e}]")
                erros_acumulados.append(f"{nome_prov}: {str(e)[:80]}")

    erro_final = (
        "ERRO CRÍTICO: Todas as IAs e chaves de contingência falharam ou atingiram o limite de cota!\n"
        "Erros registrados:\n" + "\n".join(f" - {err}" for err in erros_acumulados) + "\n\n"
        "Sugestões:\n"
        "1. Adicione uma segunda chave gratuita do Google AI Studio em 'Configurações > IA'.\n"
        "2. Ou ative o Groq (console.groq.com) com a chave gratuita para 14.400 requisições/dia."
    )
    avisar(erro_final)
    raise RuntimeError(erro_final)

