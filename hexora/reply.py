"""The answer type every skill returns, and a few shared words."""

from __future__ import annotations

import random
from dataclasses import dataclass, field


OK = ["Tamam.", "Hemen.", "Oldu.", "Peki.", "Tamamdır."]


def pick(xs):
    return random.choice(xs)


@dataclass
class Reply:
    text: str
    ok: bool = True
    kind: str = "say"            # say | done | info | error | unknown
    data: dict = field(default_factory=dict)
