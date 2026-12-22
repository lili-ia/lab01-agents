"""Базова лінія: один виклик LLM без циклу, дій і середовища."""

from agent.reasoning import LLMReply, generate


def one_shot_answer(goal: str) -> LLMReply:
    return generate(goal)
