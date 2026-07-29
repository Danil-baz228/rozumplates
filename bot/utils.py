from __future__ import annotations

import re


NUMBER_RE = re.compile(r"^\d{1,4}$")
PACK_TOKEN_RE = re.compile(r"^\d{1,4}(?:\s*-\s*\d{1,4})?$")


class ValidationError(ValueError):
    pass


def normalize_number(raw: str) -> str:
    number = re.sub(r"\D", "", raw or "")
    if not NUMBER_RE.fullmatch(number):
        raise ValidationError("Введи від 1 до 4 цифр. Наприклад: 6006 або 007.")
    return number.zfill(4)


def _normalize_endpoint(raw: str) -> str:
    if not NUMBER_RE.fullmatch(raw):
        raise ValidationError(f"Неправильний край шаблону: {raw}")
    return raw.zfill(4)


def expand_pack_token(token: str) -> list[str]:
    token = token.strip()
    if not token:
        return []

    if not PACK_TOKEN_RE.fullmatch(token):
        raise ValidationError(f"Не розумію шаблон: {token}")

    if "-" not in token:
        return [normalize_number(token)]

    left_raw, right_raw = [part.strip() for part in token.split("-", 1)]
    left = _normalize_endpoint(left_raw)
    right = _normalize_endpoint(right_raw)

    changed_positions = [idx for idx, (a, b) in enumerate(zip(left, right)) if a != b]
    if not changed_positions:
        return [left]

    start_digits = {left[idx] for idx in changed_positions}
    end_digits = {right[idx] for idx in changed_positions}
    if len(start_digits) != 1 or len(end_digits) != 1:
        raise ValidationError(
            f"Шаблон {token} занадто широкий. Працює формат типу 1001-9009 або 0100-0900."
        )

    start = int(next(iter(start_digits)))
    end = int(next(iter(end_digits)))
    step = 1 if end >= start else -1

    values: list[str] = []
    for digit in range(start, end + step, step):
        digits = list(left)
        for idx in changed_positions:
            digits[idx] = str(digit)
        values.append("".join(digits))
    return values


def expand_pack_patterns(raw: str, max_count: int = 40) -> list[str]:
    tokens = [token for token in re.split(r"[\s,;]+", raw.strip()) if token]
    if not tokens:
        raise ValidationError("Введи хоча б один шаблон. Наприклад: 1001-9009")

    numbers: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        for number in expand_pack_token(token):
            if number in seen:
                continue
            seen.add(number)
            numbers.append(number)
            if len(numbers) > max_count:
                raise ValidationError(f"Забагато комбінацій. Максимум за один раз: {max_count}.")
    return numbers

