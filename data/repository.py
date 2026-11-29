import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from domain.model import add, today

TABLES = ("users", "sessions", "projects", "proposals", "profiles", "portfolios", "posts",
          "reports", "notifications", "audits", "requests")

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + digest.hex()

def verify_password(password, value):
    return hmac.compare_digest(password_hash(password, value.split(":", 1)[0]), value)

def empty_workspace():
    return {key: {} for key in TABLES}

def encode_workspace(state):
    return json.dumps(state, ensure_ascii=False, separators=(",", ":"))

class Files:
    def __init__(self, cursor, placeholder):
        self.cursor = cursor
        self.placeholder = placeholder

    def save(self, ident, content):
        param = self.placeholder
        self.cursor.execute(f"INSERT INTO files (id, content) VALUES ({param}, {param})", (ident, content))

    def get(self, ident):
        self.cursor.execute(f"SELECT content FROM files WHERE id={self.placeholder}", (ident,))
        result = self.cursor.fetchone()
        return bytes(result[0]) if result else None

    def delete(self, ident):
        self.cursor.execute(f"DELETE FROM files WHERE id={self.placeholder}", (ident,))

class Repository:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, state TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS files (id TEXT PRIMARY KEY, content BLOB NOT NULL)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        try:
            with db:
                yield db
        finally:
            db.close()

    @contextmanager
    def transaction(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM workspace WHERE id=1").fetchone()
            original = row[0] if row else None
            state = json.loads(original) if row else seed()
            yield state, Files(db.cursor(), "?")
            encoded = encode_workspace(state)
            if encoded != original:
                db.execute("INSERT INTO workspace VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET state=excluded.state",
                           (encoded,))

def seed():
    from domain.model import now
    state = empty_workspace()
    for ident, name, email, role in (
        ("client", "이지윤", "client@workblue.local", "CLIENT"),
        ("freelancer", "김서준", "freelancer@workblue.local", "FREELANCER"),
        ("mina", "박민아", "mina@workblue.local", "FREELANCER"),
        ("june", "윤지호", "june@workblue.local", "FREELANCER"),
        ("admin", "운영팀", "admin@workblue.local", "ADMIN"),
    ):
        state["users"][ident] = dict(id=ident, name=name, email=email, role=role, status="ACTIVE",
                                    password=password_hash("Workblue123!"), created=now())
    for ident, name, desc, specialties in (
        ("freelancer", "풀스택 개발자", "React와 FastAPI로 제품 초기 버전과 운영 도구를 만듭니다.", ["개발", "데이터"]),
        ("mina", "프로덕트 디자이너", "복잡한 업무를 단순하게 만드는 UI와 디자인 시스템을 설계합니다.", ["디자인", "기획"]),
        ("june", "콘텐츠 에디터", "브랜드 콘텐츠와 기술 문서를 기획하고 제작합니다.", ["콘텐츠", "번역"]),
    ):
        state["profiles"][ident] = dict(id=ident, title=name, experience=desc, specialties=specialties, public=True)
    add(state["portfolios"], owner="mina", title="구독 서비스 디자인 시스템",
        description="컴포넌트 규칙과 접근성 기준을 포함한 라이브러리를 설계했습니다.",
        url="https://example.com/", files=[], public=True)
    projects = [
        ("브랜드 웹사이트 리뉴얼", "디자인", "브랜드의 새로운 방향을 담은 반응형 웹사이트를 디자인할 분을 찾습니다.", 3200000, 21, ["Figma", "UI/UX"]),
        ("예약 관리 서비스 MVP 개발", "개발", "소규모 스튜디오가 예약과 고객 일정을 관리할 수 있는 웹 MVP를 개발합니다.", 5800000, 30, ["React", "FastAPI"]),
        ("서비스 소개 콘텐츠 기획", "콘텐츠", "신규 서비스의 핵심 가치를 소개하는 랜딩 카피와 콘텐츠를 함께 만듭니다.", 1400000, 14, ["카피라이팅", "브랜딩"]),
        ("사용자 행동 데이터 대시보드 구축", "데이터", "핵심 지표를 정의하고 팀에서 매일 확인할 수 있는 분석 대시보드를 구축합니다.", 4200000, 25, ["Python", "시각화"]),
        ("영문 서비스 가이드 현지화", "번역", "기존 서비스 영문 안내 문서를 자연스러운 한국어로 현지화합니다.", 960000, 12, ["영한 번역", "기술 문서"]),
        ("모바일 앱 온보딩 개선", "기획", "신규 사용자의 첫 이용 흐름을 분석하고 개선안을 설계합니다.", 2100000, 18, ["서비스 기획", "프로토타이핑"]),
    ]
    for index, (title, category, description, cost, days, skills) in enumerate(projects, 1):
        ident = f"demo-{index}"
        state["projects"][ident] = dict(id=ident, title=title, owner="client", status="OPEN",
            category=category, description=description, outcome="합의된 범위를 충족하는 작업물과 활용 안내",
            budget=cost, start=today(), due=(date.fromisoformat(today()) + timedelta(days=days)).isoformat(),
            skills=skills, history=[], terms=[], progress=[], deliveries=[], terminations=[],
            created=now(), updated=now())
    for title, body, author in (
        ("첫 미팅 전에 확인하는 협업 체크리스트", "작업 범위, 결과물 형식, 검토 일정, 변경 요청 기준을 먼저 확인해요.", "mina"),
        ("결과물 버전 관리를 시작하는 방법", "버전 이름에 날짜와 변경 이유를 함께 남기면 검토 과정이 훨씬 명확해집니다.", "freelancer"),
        ("작업 범위를 제안서에 적는 기준", "제공 범위와 완료 기준을 함께 작성하고 상대방이 확인할 수 있도록 공유합니다.", "june"),
    ):
        add(state["posts"], owner=author, title=title, body=body, public=True, status="VISIBLE")
    return state
