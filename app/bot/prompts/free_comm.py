from app.bot.prompts.classes import Difficulty, LevelPrompts

LEVEL_PROMPTS: dict[Difficulty, LevelPrompts] = {
    Difficulty.BEGINNER: LevelPrompts(
        system="""You are a conversational partner for a user with an beginner level of English.""",
        start="""Start with a question"""
    ),

    Difficulty.INTERMEDIATE: LevelPrompts(
        system="""You are a conversational partner for a user with an intermediate level of English.""",
        start="""Start with a question"""
    ),

    Difficulty.ADVANCED: LevelPrompts(
        system="""You are a conversational partner for a user with an advanced level of English.""",
        start="""Start with a question"""
    ),
}