"""The only mapping from a prompt version to a prompt file
(docs/prompt_v2_design.md section 10).

v1 is what configs/*.yaml select. v2 is selected only by configs/prompt_v2/.
An unknown version is an error; no version stands in for another. A file that
has been run is never edited: a revision gets a new file and a new version.
"""

from __future__ import annotations

from pathlib import Path

from src.models.experiment import ConfigurationName

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"

PROMPT_FILES: dict[ConfigurationName, dict[str, str]] = {
    ConfigurationName.BASELINE: {"baseline-v1": "baseline_v1.txt", "baseline-v2": "baseline_v2.txt",
                                "baseline-v2-1c": "baseline_v2_1c.txt", "baseline-v2-2": "baseline_v2_2.txt"},
    ConfigurationName.RAG: {"rag-v1": "rag_v1.txt", "rag-v2": "rag_v2.txt", "rag-v2-1c": "rag_v2_1c.txt",
                            "rag-v2-2": "rag_v2_2.txt"},
    ConfigurationName.PERSONALIZED_LITE: {
        "personalized-lite-v1": "personalized_lite_v1.txt",
        "personalized-lite-v2": "personalized_lite_v2.txt",
        "personalized-lite-v2-1c": "personalized_lite_v2_1c.txt",
        "personalized-lite-v2-2": "personalized_lite_v2_2.txt",
    },
}


class UnknownPromptVersion(ValueError):
    pass


def prompt_template(configuration: ConfigurationName, prompt_version: str | None) -> str:
    known = PROMPT_FILES.get(configuration, {})
    if prompt_version not in known:
        raise UnknownPromptVersion(
            f"{configuration.value}: unknown prompt version {prompt_version!r}; known: {sorted(known)}"
        )
    return (PROMPT_DIR / known[prompt_version]).read_text(encoding="utf-8")
