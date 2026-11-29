import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

HOUR_72 = 72 * 3600
BUSINESS = ("CLIENT", "FREELANCER")
ACTIVE_WORK = ("IN_PROGRESS", "REVIEW", "REVISION")
FINAL = ("COMPLETED", "CANCELLED", "TERMINATED")
CATEGORIES = ("개발", "디자인", "기획", "콘텐츠", "번역", "데이터")
KST = timezone(timedelta(hours=9))

class DomainError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def require(condition, message, status=400):
    if not condition:
        raise DomainError(message, status)

def now():
    return int(time.time())

def today():
    return datetime.now(KST).date().isoformat()

def uid():
    return uuid.uuid4().hex

def string(data, key, label, maximum, minimum=1):
    raw = data.get(key, "")
    value = raw.strip() if isinstance(raw, str) else ""
    require(minimum <= len(value) <= maximum, f"{label}을(를) {minimum}~{maximum}자로 입력해 주세요.")
    return value

def flag(data, key):
    return data.get(key) is True

def pick(data, key, values, label):
    value = data.get(key)
    require(value in values, f"{label}을(를) 선택해 주세요.")
    return value

def schedule(data, earliest=None):
    start = string(data, "start", "시작일", 10, 10)
    due = string(data, "due", "제출 기한", 10, 10)
    try:
        require(date.fromisoformat(start).isoformat() == start and date.fromisoformat(due).isoformat() == due,
                "날짜 형식을 확인해 주세요.")
    except ValueError:
        raise DomainError("날짜 형식을 확인해 주세요.") from None
    require(earliest is None or start >= earliest, "시작일은 등록일 이후여야 합니다.")
    require(due >= start, "제출 기한은 시작일 이후여야 합니다.")
    return {"start": start, "due": due}

def budget(data):
    value = data.get("budget")
    if value is None or value == "":
        return None
    require(type(value) is int and 0 <= value <= 9007199254740991, "예산은 0원 이상의 정수로 입력해 주세요.")
    return value

def tags(data, key, allowed=None):
    raw = data.get(key, [])
    require(isinstance(raw, list) and 1 <= len(raw) <= 12, "전문 분야 또는 기술을 한 개 이상 입력해 주세요.")
    values = list(dict.fromkeys(string({"v": item}, "v", "분야·기술", 32) for item in raw))
    require(allowed is None or all(item in allowed for item in values), "지원하는 분야를 선택해 주세요.")
    return values

def https_url(data):
    link = string(data, "url", "참고 링크", 2048, 0)
    if link:
        try:
            url = urlsplit(link)
            require(url.scheme == "https" and url.hostname and not url.username and not re.search(r"\s", link),
                    "유효한 HTTPS 링크를 입력해 주세요.")
            _ = url.port
        except ValueError:
            raise DomainError("유효한 HTTPS 링크를 입력해 주세요.") from None
    return link

def add(collection, **fields):
    record = {"id": uid(), "created": now(), **fields}
    collection[record["id"]] = record
    return record
