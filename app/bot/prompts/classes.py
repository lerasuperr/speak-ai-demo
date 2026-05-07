from enum import Enum
from dataclasses import dataclass

class Difficulty(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

@dataclass(frozen=True)
class LevelPrompts:
    system: str
    start: str