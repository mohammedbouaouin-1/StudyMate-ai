import json
import re
import time
from abc import ABC, abstractmethod
from typing import TypeVar

import requests
from pydantic import BaseModel, ValidationError

from src.config import Settings
from src.models.schemas import (
    DifficultyLevel,
    GeneratedQuestion,
    GeneratedQuizPayload,
    KeyTerm,
    QuestionType,
    RAGAnswerPayload,
    StudySummaryPayload,
)

from src.services.llm_prompts import build_quiz_prompt, build_rag_prompt, build_summary_prompt

PROMPT_VERSION = "v1.3"
TModel = TypeVar("TModel", bound=BaseModel)


class LLMError(Exception):
    pass


class LLMConfigurationError(LLMError):
    pass


class LLMGenerationError(LLMError):
    pass


class BaseLLMProvider(ABC):
    model_name: str = "base"
    prompt_version: str = PROMPT_VERSION

    @abstractmethod
    def generate_quiz(
        self,
        context: str,
        topics: list[str],
        num_questions: int = 5,
        difficulty: DifficultyLevel = "moyen",
        question_type: QuestionType = "qcm",
    ) -> GeneratedQuizPayload:
        pass

    @abstractmethod
    def generate_summary(self, title: str, context: str) -> StudySummaryPayload:
        pass

    @abstractmethod
    def answer_question(
        self,
        question: str,
        passages: list[tuple[str, str]],
    ) -> RAGAnswerPayload:
        pass


class StructuredLLMProvider(BaseLLMProvider):
    """Gemini et Ollama utilisent les mêmes consignes ; seul l'appel réseau diffère."""

    max_context_chars: int

    def generate_quiz(
        self,
        context: str,
        topics: list[str],
        num_questions: int = 5,
        difficulty: DifficultyLevel = "moyen",
        question_type: QuestionType = "qcm",
    ) -> GeneratedQuizPayload:
        prompt = build_quiz_prompt(
            context=context,
            topics=topics,
            num_questions=num_questions,
            difficulty=difficulty,
            question_type=question_type,
            max_context_chars=self.max_context_chars,
        )
        return self._generate_structured(prompt, GeneratedQuizPayload)

    def generate_summary(self, title: str, context: str) -> StudySummaryPayload:
        prompt = build_summary_prompt(
            title=title,
            context=context,
            max_context_chars=self.max_context_chars,
        )
        return self._generate_structured(prompt, StudySummaryPayload)

    def answer_question(
        self,
        question: str,
        passages: list[tuple[str, str]],
    ) -> RAGAnswerPayload:
        prompt = build_rag_prompt(
            question=question,
            passages=passages,
            max_context_chars=self.max_context_chars,
        )
        return self._generate_structured(prompt, RAGAnswerPayload)

    @abstractmethod
    def _generate_structured(self, prompt: str, schema_cls: type[TModel]) -> TModel:
        pass


class GeminiLLMProvider(StructuredLLMProvider):
    FALLBACK_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-3.8-flash",
        max_context_chars: int = 12000,
        max_retries: int = 1,
    ) -> None:
        if not api_key or api_key == "your_gemini_api_key_here":
            raise LLMConfigurationError(
                "Clé GEMINI_API_KEY manquante dans .env (ou passez LLM_PROVIDER=mock)."
            )
        self.api_key = api_key
        self.model_name = model_name
        self.max_context_chars = max_context_chars
        self.max_retries = max_retries

    def _generate_structured(self, prompt: str, schema_cls: type[TModel]) -> TModel:
        try:
            from google import genai
            from google.genai import errors as genai_errors
            from google.genai import types
        except ImportError as exc:
            raise LLMConfigurationError(
                "Le package 'google-genai' n'est pas installé (pip install google-genai)."
            ) from exc

        try:
            import httpx2
        except ImportError:
            network_errors: tuple[type[Exception], ...] = (TimeoutError, OSError)
        else:
            network_errors = (TimeoutError, OSError, httpx2.HTTPError)

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=35000),
        )
        candidate_models = [self.model_name] + [
            m for m in self.FALLBACK_MODELS if m != self.model_name
        ]
        last_error: Exception | None = None

        for model_name in candidate_models:
            supports_thinking_budget = "lite" not in model_name.lower()
            for attempt in range(self.max_retries + 1):
                try:
                    config_kwargs: dict[str, object] = {
                        "response_mime_type": "application/json",
                        "response_schema": schema_cls,
                        "temperature": 0.3,
                    }
                    if supports_thinking_budget:
                        config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)

                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(**config_kwargs),
                    )
                    if not response.text:
                        raise LLMGenerationError("Réponse vide retournée par Gemini.")
                    payload = schema_cls.model_validate_json(response.text)
                    self.model_name = model_name
                    return payload
                except genai_errors.APIError as exc:
                    last_error = exc
                    status_code = getattr(exc, "code", None)
                    if status_code in (401, 403):
                        raise LLMConfigurationError("Accès Gemini refusé. Vérifiez la clé API et ses autorisations.") from exc
                    if status_code == 400 and supports_thinking_budget:
                        supports_thinking_budget = False
                        continue
                    if status_code in (429, 503):
                        if attempt < self.max_retries:
                            time.sleep(1.0 * (attempt + 1))
                            continue
                        break
                    if status_code in (400, 404):
                        break
                except (ValidationError, ValueError, LLMGenerationError, *network_errors) as exc:
                    last_error = exc
                    if attempt < self.max_retries:
                        time.sleep(1.0)

        raise LLMGenerationError(
            "Le service Gemini est temporairement indisponible ou trop lent. "
            "Vérifiez le modèle configuré et la connexion, puis réessayez."
        ) from last_error


class OllamaLLMProvider(StructuredLLMProvider):
    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model_name: str = "llama3.1",
        max_context_chars: int = 12000,
        timeout_seconds: int = 90,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.max_context_chars = max_context_chars
        self.timeout_seconds = timeout_seconds

    def _generate_structured(self, prompt: str, schema_cls: type[TModel]) -> TModel:
        schema_json = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
        full_prompt = f"{prompt}\nSchéma JSON :\n{schema_json}\n"

        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": full_prompt,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.3},
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            raw_output = response.json().get("response", "")
            return _parse_json_payload(raw_output, schema_cls)
        except (requests.RequestException, ValidationError, ValueError) as exc:
            raise LLMGenerationError(
                "Échec avec Ollama. Vérifiez que le serveur et le modèle sont disponibles."
            ) from exc


class MockLLMProvider(BaseLLMProvider):
    model_name: str = "mock-v1"

    def generate_quiz(
        self,
        context: str,
        topics: list[str],
        num_questions: int = 5,
        difficulty: DifficultyLevel = "moyen",
        question_type: QuestionType = "qcm",
    ) -> GeneratedQuizPayload:
        available_topics = topics if topics else ["Notion générale"]
        excerpt = context[:160].strip() if context else "Extrait de cours"

        questions: list[GeneratedQuestion] = []
        for idx in range(max(1, num_questions)):
            topic = available_topics[idx % len(available_topics)]
            if question_type == "vrai_faux":
                choices = ["Vrai", "Faux"]
                correct_answer = "Vrai"
                statement = f"Vrai ou Faux (#{idx + 1}) : le cours traite de « {topic} » ?"
            else:
                correct_answer = f"Définition correcte liée à {topic}"
                choices = [
                    correct_answer,
                    "Proposition incorrecte A",
                    "Proposition incorrecte B",
                    "Proposition incorrecte C",
                ]
                statement = (
                    f"Question #{idx + 1} : quelle affirmation correspond au cours sur « {topic} » ?"
                )

            questions.append(
                GeneratedQuestion(
                    statement=statement,
                    question_type=question_type,
                    choices=choices,
                    correct_answer=correct_answer,
                    explanation=f"Explication basée sur l'extrait : {excerpt}",
                    topic_name=topic,
                    source_excerpt=excerpt,
                    difficulty=difficulty,
                )
            )

        return GeneratedQuizPayload(questions=questions)

    def generate_summary(self, title: str, context: str) -> StudySummaryPayload:
        excerpt = context[:240].strip() if context else "Contenu du support de cours."
        return StudySummaryPayload(
            title=f"Fiche de synthèse — {title}",
            overview=(
                f"Cette fiche résume les notions essentielles de « {title} ». "
                f"Extrait principal : {excerpt}"
            ),
            key_points=[
                f"Comprendre le principe central présenté dans {title}.",
                "Identifier les mécanismes, hypothèses et limites évoqués dans le cours.",
                "Relier chaque notion théorique aux métriques ou exemples d'application.",
                "Vérifier sa maîtrise à l'aide d'un quiz ciblé après relecture.",
            ],
            definitions=[
                KeyTerm(
                    term=title,
                    definition="Concept principal extrait du document de cours importé.",
                ),
                KeyTerm(
                    term="Généralisation",
                    definition="Capacité d'une méthode ou d'un modèle à rester fiable sur de nouveaux cas.",
                ),
            ],
            common_pitfalls=[
                "Apprendre les définitions sans vérifier leur contexte d'utilisation.",
                "Confondre les indicateurs d'évaluation entre eux lors d'un QCM.",
            ],
        )

    def answer_question(
        self,
        question: str,
        passages: list[tuple[str, str]],
    ) -> RAGAnswerPayload:
        if not passages:
            return RAGAnswerPayload(
                answer="Aucun extrait pertinent n'a été trouvé dans ce document.",
                key_takeaway="Vérifiez que le document importé couvre ce sujet.",
                citations=[],
                grounded=False,
            )

        top_title, top_content = passages[0]
        snippet = top_content[:260].strip()
        citations = [title for title, _ in passages]
        return RAGAnswerPayload(
            answer=(
                f"D'après la section « {top_title} », le cours explique directement ce point "
                f"en lien avec votre question (« {question.strip()} ») : {snippet}"
            ),
            key_takeaway=f"Référez-vous en priorité à « {top_title} » pour ce concept.",
            citations=citations,
            grounded=True,
        )


def create_llm_provider(settings: Settings) -> BaseLLMProvider:
    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
            max_context_chars=settings.max_context_chars,
        )
    if provider == "ollama":
        return OllamaLLMProvider(
            base_url=settings.ollama_base_url,
            model_name=settings.ollama_model,
            max_context_chars=settings.max_context_chars,
        )
    if provider == "mock":
        return MockLLMProvider()

    raise LLMConfigurationError(
        f"Fournisseur LLM inconnu : '{settings.llm_provider}' (attendu : gemini, ollama ou mock)."
    )


def _parse_json_payload(raw_text: str, schema_cls: type[TModel]) -> TModel:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    return schema_cls.model_validate_json(cleaned)
