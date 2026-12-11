"""Assistant IA : conversation persistante, outils locaux, confirmation.

Boucle d'outils compatible OpenAI : le modele peut demander l'execution
d'un outil local (stats PC, creation de note...). Toute action marquee
"sensible" passe par la ConfirmationGate avant execution.
"""
import json

from PySide6.QtCore import QObject, Signal

from novadesk.core.errors import NovaDeskError
from novadesk.core.logging_setup import get_child
from novadesk.security.secure_store import load_api_key

log = get_child("ai")

SYSTEM_PROMPT = (
    "Tu es l'assistant integre de NOVA DESK, un centre de controle Windows. "
    "Tu reponds en francais, de facon claire et concise. Tu peux expliquer des "
    "problemes informatiques, resumer des textes, aider a rediger et organiser "
    "des taches. Tu disposes d'outils locaux ; demande confirmation a "
    "l'utilisateur avant toute action importante sur le PC."
)

TOOLS_SPEC = [
    {
        "type": "function",
        "function": {
            "name": "get_pc_stats",
            "description": "Obtenir CPU, RAM, disque, batterie et reseau du PC de l'utilisateur.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Creer une note dans NOVA DESK pour l'utilisateur.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_volume",
            "description": "Augmenter, baisser ou couper le volume systeme (action sensible).",
            "parameters": {
                "type": "object",
                "properties": {
                    "direction": {
                        "type": "string",
                        "enum": ["up", "down", "mute"],
                    }
                },
                "required": ["direction"],
            },
        },
    },
]


class AssistantEngine(QObject):
    """Execute les tours de conversation dans un thread dedie."""

    reply_ready = Signal(str)
    tool_used = Signal(str)          # description lisible de l'outil execute
    error = Signal(str)
    busy_changed = Signal(bool)

    def __init__(self, settings, gate, tools_impl, db=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.gate = gate
        self.tools_impl = tools_impl  # dict nom -> callable
        self.db = db
        self.history = []
        self.load_history()

    def load_history(self):
        """Recharge la conversation precedente depuis SQLite."""
        if self.db is None:
            return
        try:
            max_history = self.settings.get("ai.max_history", 20)
            rows = self.db.query(
                "SELECT role, content FROM chat_messages ORDER BY id DESC LIMIT ?",
                (max_history * 2,),
            )
            self.history = [
                {"role": r["role"], "content": r["content"]}
                for r in reversed(rows)
            ]
        except Exception:
            log.warning("Historique IA illisible, demarrage a neuf.")

    def send(self, user_text: str):
        from threading import Thread
        thread = Thread(target=self._run, args=(user_text,), daemon=True)
        thread.start()

    def _run(self, user_text: str):
        self.busy_changed.emit(True)
        try:
            answer = self._chat_loop(user_text)
            self.reply_ready.emit(answer)
        except NovaDeskError as exc:
            self.error.emit(str(exc))
        except Exception as exc:
            log.exception("Erreur assistant")
            self.error.emit(f"Erreur inattendue : {exc}")
        finally:
            self.busy_changed.emit(False)

    def _chat_loop(self, user_text: str) -> str:
        from novadesk.modules.ai_assistant.provider import build_provider
        provider = build_provider(self.settings, load_api_key())
        max_history = self.settings.get("ai.max_history", 20)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += self.history[-max_history:]
        messages.append({"role": "user", "content": user_text})

        for _ in range(5):
            message = provider.chat(messages, tools=TOOLS_SPEC)
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                self._remember(user_text, message.get("content", ""))
                return message.get("content", "")
            messages.append(message)
            for call in tool_calls:
                result = self._execute_tool(call)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", "0"),
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
        raise NovaDeskError("L'assistant a boucle trop longtemps sur des outils.")

    def _execute_tool(self, call) -> object:
        name = call["function"]["name"]
        try:
            args = json.loads(call["function"].get("arguments") or "{}")
        except json.JSONDecodeError:
            args = {}
        log.info("Outil demande: %s %s", name, args)
        if name == "set_volume":
            label = {"up": "monter", "down": "baisser", "mute": "couper"}[args.get("direction", "up")]
            allowed = self.gate.confirm(
                "Action demandee par l'assistant",
                f"L'assistant demande a {label} le volume systeme. Autoriser ?",
            )
            if not allowed:
                return {"ok": False, "error": "Refuse par l'utilisateur."}
        try:
            result = self.tools_impl[name](**args)
            self.tool_used.emit(f"Outil execute : {name}")
            return result
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _remember(self, user_text, answer):
        self.history.append({"role": "user", "content": user_text})
        self.history.append({"role": "assistant", "content": answer})
        max_history = self.settings.get("ai.max_history", 20) * 2
        self.history = self.history[-max_history:]
        if self.db is not None:
            try:
                self.db.execute(
                    "INSERT INTO chat_messages (role, content) VALUES (?, ?)",
                    ("user", user_text),
                )
                self.db.execute(
                    "INSERT INTO chat_messages (role, content) VALUES (?, ?)",
                    ("assistant", answer),
                )
            except Exception:
                log.warning("Sauvegarde de la conversation impossible.")

    def clear_history(self):
        self.history = []
        if self.db is not None:
            try:
                self.db.execute("DELETE FROM chat_messages")
            except Exception:
                pass
