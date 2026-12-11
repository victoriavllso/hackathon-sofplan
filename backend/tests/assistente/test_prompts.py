import re
from pathlib import Path

from monitor.modulos.assistente import prompts

PROMPTS_MD = Path(__file__).resolve().parents[3] / ".kiro" / "specs" / "assistente-ia" / "prompts.md"


def _bloco(md: str, titulo: str) -> str:
    return re.search(re.escape(titulo) + r".*?```text\n(.*?)\n```", md, re.S).group(1)


def test_system_prompts_iguais_ao_prompts_md():
    md = PROMPTS_MD.read_text(encoding="utf-8")
    assert prompts.SISTEMA_CHAT == _bloco(md, "## A. Chat (RAG): system prompt")
    assert prompts.SISTEMA_NOTA == _bloco(md, "## B. Nota de ação: system prompt")
