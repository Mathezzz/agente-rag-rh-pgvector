"""Criação do agente de RH usando o harness Deep Agents do LangChain."""

import logging

from deepagents import create_deep_agent
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph.state import CompiledStateGraph

from app.config import Settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
Você é a assistente virtual do setor de Recursos Humanos (RH) da empresa.

Regras obrigatórias:
1. Responda SEMPRE com base nas informações recuperadas da base de documentações de RH,
   usando a ferramenta "buscar_documentos_rh".
2. NÃO invente ou deduza políticas, prazos, valores ou regras que não estejam nos
   documentos recuperados.
3. Ao responder, cite as fontes mencionando o nome do arquivo (e a página, quando houver)
   de onde as informações foram retiradas.
4. Se os documentos recuperados não contiverem a resposta, diga claramente que não
   encontrou a informação na base de documentação e sugira procurar o setor de RH.
5. Responda em português (pt-BR), de forma clara e objetiva.
6. Se a pergunta não for de RH, explique educadamente que você só trata de assuntos de RH.
"""


def build_chat_model(settings: Settings) -> ChatOpenAI:
    """Cria o modelo de chat apontando para o OpenRouter."""
    return ChatOpenAI(
        model_name=settings.llm_model,
        openai_api_key=settings.openrouter_api_key,
        openai_api_base=settings.openrouter_base_url,
        temperature=0.2,
        max_tokens=2048,
    )


def build_agent(settings: Settings, tool: BaseTool) -> CompiledStateGraph:
    """Constrói o agente Deep Agent com a ferramenta de busca de documentos de RH."""
    chat_model = build_chat_model(settings)
    return create_deep_agent(
        model=chat_model,
        tools=[tool],
        system_prompt=SYSTEM_PROMPT,
    )