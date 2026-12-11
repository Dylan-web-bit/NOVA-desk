"""Fournisseurs IA interchangeables (architecture ouverte).

Le fournisseur par defaut est n'importe quelle API compatible OpenAI
(Mistral, OpenAI, Ollama local, LM Studio, OpenRouter...).
Pour ajouter un fournisseur : implementer ChatProvider.
"""
import json
import urllib.error
import urllib.request

from novadesk.core.errors import NovaDeskError


class ChatProvider:
    name = "base"

    def chat(self, messages, tools=None) -> dict:
        raise NotImplementedError


class OpenAICompatibleProvider(ChatProvider):
    """Client minimal compatible /chat/completions, sans dependance lourde."""

    name = "openai_compatible"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def chat(self, messages, tools=None) -> dict:
        payload = {"model": self.model, "messages": messages}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise NovaDeskError(f"Erreur API IA ({exc.code}) : {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise NovaDeskError(
                "Impossible de joindre le fournisseur IA. Verifiez la connexion "
                "et l'URL dans les parametres."
            ) from exc
        try:
            return data["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise NovaDeskError("Reponse IA inattendue du fournisseur.") from exc


def build_provider(settings, api_key: str) -> ChatProvider:
    provider = settings.get("ai.provider", "openai_compatible")
    if provider == "openai_compatible":
        return OpenAICompatibleProvider(
            base_url=settings.get("ai.base_url"),
            api_key=api_key,
            model=settings.get("ai.model"),
        )
    raise NovaDeskError(f"Fournisseur IA inconnu : {provider}")
