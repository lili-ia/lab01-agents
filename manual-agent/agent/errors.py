class DecisionError(Exception):
    """Рішення моделі неможливо виконати: хибний JSON, дія або аргументи."""


class TransientLLMError(Exception):
    """Тимчасовий збій API (429, 5xx, мережа): виклик варто повторити."""
