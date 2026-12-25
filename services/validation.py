

class Error(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def clean(value, limit, field):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise Error(f"Поле «{field}» должно содержать от 1 до {limit} символов.")
    return value.strip()


def number(value, limit, field):
    if type(value) is not int or not 1 <= value <= limit:
        raise Error(f"{field} — целое число от 1 до {limit}.")
    return value


def normalize(value):
    return " ".join(value.casefold().split())


def valid_selection(indices, option_count):
    if not isinstance(indices, list) or len(indices) > option_count:
        return False
    if any(type(i) is not int or not 0 <= i < option_count for i in indices):
        return False
    return len(indices) == len(set(indices))
