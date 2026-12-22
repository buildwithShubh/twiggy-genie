"""What a turn needs: the parsed message, the user's profile and the conversation state."""
from dataclasses import dataclass, field

from agent.nlu import Parsed
from agent.tools.mcp_client import Emit, McpTools
from backend.app.services import safety


@dataclass
class Profile:
    diet: str
    allergens: list[str]
    city: str
    budget: int | None


@dataclass
class Turn:
    message: str
    parsed: Parsed
    profile: Profile
    state: dict
    tools: McpTools
    emit: Emit
    history: list[dict] = field(default_factory=list)
    reply: str = ""
    usage: dict = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})

    # ---- constraints stated during this conversation (they only ever tighten) ----
    @property
    def constraints(self) -> dict:
        return self.state.setdefault("constraints", {"allergens": [], "diet": None, "budget": None})

    def absorb_constraints(self) -> list[str]:
        c, p = self.constraints, self.parsed
        new = [a for a in p.allergens if a not in c["allergens"] and a not in self.profile.allergens]
        c["allergens"] = list(dict.fromkeys([*c["allergens"], *p.allergens]))
        if p.diet:
            c["diet"] = safety.stricter_diet(c["diet"] or "nonveg", p.diet)
        if p.budget:
            c["budget"] = p.budget
        return new

    @property
    def diet(self) -> str:
        return safety.stricter_diet(self.profile.diet, self.constraints["diet"])

    @property
    def allergens(self) -> list[str]:
        return safety.normalize_allergens([*self.profile.allergens, *self.constraints["allergens"]])

    @property
    def budget(self) -> int | None:
        limits = [v for v in (self.profile.budget, self.constraints["budget"]) if v]
        return min(limits, default=None)

    async def say(self, text: str) -> None:
        """Stream the reply word by word."""
        chunk = ("\n" if self.reply else "") + text
        self.reply += chunk
        words = chunk.split(" ")
        for i, word in enumerate(words):
            await self.emit({"type": "token", "text": word + (" " if i < len(words) - 1 else "")})
