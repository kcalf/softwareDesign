"""Exercise HTTP handlers and persisted workflows without an external test dependency."""
import base64
import io
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPResponse
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from data.repository import Repository, seed
from domain.model import now, today
from domain.workspace import Workspace
from server import Handler, MAX_BODY, RENDER_MAX_BODY, create_repository

class Wire:
    def __init__(self, data):
        self.data = data
        self.output = bytearray()

    def makefile(self, mode, *args):
        return io.BytesIO(self.data if mode == "rb" else self.output)

    def sendall(self, data):
        self.output.extend(data)

class QuietHandler(Handler):
    def log_message(self, *args):
        pass

class Browser:
    def __init__(self, server):
        self.server = server
        self.cookie = ""
        self.origin = None
        self.set_cookie = None

    def request(self, path, data=None, expect=200):
        method = "GET" if data is None else "POST"
        payload = json.dumps(data).encode() if data is not None else b""
        origin_header = f"Origin: {self.origin}\r\n" if self.origin else ""
        header = (f"{method} {path} HTTP/1.0\r\nHost: 127.0.0.1:18437\r\n{origin_header}"
                  f"Cookie: {self.cookie}\r\nContent-Type: application/json\r\n"
                  f"Content-Length: {len(payload)}\r\n\r\n").encode()
        request = Wire(header+payload)
        QuietHandler(request, ("127.0.0.1", 10000), self.server)
        response = HTTPResponse(Wire(bytes(request.output)))
        response.begin()
        body = response.read()
        if response.status != expect:
            raise AssertionError(f"{method} {path}: expected {expect}, got {response.status}: {body[:300]!r}")
        self.set_cookie = response.getheader("Set-Cookie")
        if self.set_cookie:
            self.cookie = self.set_cookie.split(";", 1)[0]
        return json.loads(body) if response.getheader("Content-Type").startswith("application/json") else body

    def get(self, path, expect=200):
        return self.request("/api/"+path, expect=expect)

    def post(self, path, expect=200, **data):
        return self.request("/api/"+path, data, expect)

    def role(self, role):
        self.post("login", email=role+"@workblue.local", password="Workblue123!")
        return self

class Verification(unittest.TestCase):
    def setUp(self):
        self.postgres_dsn = os.environ.get("WORKBLUE_TEST_DATABASE_URL")
        if self.postgres_dsn:
            self.test_dsn = self.isolated_postgres()
        else:
            temp = tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            self.path = Path(temp.name)/"test.sqlite3"
        self.server = SimpleNamespace(repository=self.open_repository(), workspace=Workspace(),
                                      public_origin=None, demo_login=True, max_body=MAX_BODY)
        self.guest = Browser(self.server)
        self.client = Browser(self.server).role("client")
        self.freelancer = Browser(self.server).role("freelancer")

    def isolated_postgres(self):
        import psycopg2
        from psycopg2 import sql
        from psycopg2.extensions import make_dsn

        name = "workblue_test_" + uuid4().hex
        conn = psycopg2.connect(self.postgres_dsn, connect_timeout=5)
        self.addCleanup(conn.close)
        with conn, conn.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))

        def cleanup():
            with conn, conn.cursor() as cursor:
                cursor.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))

        self.addCleanup(cleanup)
        return make_dsn(self.postgres_dsn, options=f"-c search_path={name}")

    def open_repository(self):
        if not self.postgres_dsn:
            return Repository(self.path)
        from data.postgres import PostgresRepository

        def initialize(state):
            if not state["users"]:
                state.update(seed())

        return PostgresRepository(self.test_dsn, initialize)

    def test_render_https_configuration(self):
        self.server.public_origin = "https://workblue.example"
        self.server.demo_login = False
        self.server.max_body = RENDER_MAX_BODY
        self.assertEqual(self.guest.request("/health"), {"status": "ok"})
        self.assertFalse(self.guest.get("bootstrap")["demoLogin"])
        self.assertEqual(self.guest.get("bootstrap")["uploadLimit"], 21 * 1024 * 1024)
        self.guest.origin = "https://other.example"
        self.guest.post("login", expect=403, email="client@workblue.local", password="Workblue123!")
        self.guest.origin = self.server.public_origin
        self.guest.role("client")
        self.assertIn("; Secure", self.guest.set_cookie)
        with self.assertRaisesRegex(ValueError, "DATABASE_URL"):
            create_repository(None, {}, hosted=True)

    def test_postgres_provisions_private_admin_and_rotates_credentials(self):
        if not self.postgres_dsn:
            self.skipTest("Set WORKBLUE_TEST_DATABASE_URL to test PostgreSQL initialization.")
        from data.postgres import PostgresRepository
        from domain.accounts import configure_admin

        dsn = self.isolated_postgres()
        email = "operator@example.test"
        first = "example-password-1"
        second = "example-password-2"
        self.server.repository = PostgresRepository(dsn, lambda state: configure_admin(state, email, first))
        self.guest.post("login", expect=401, email="admin@workblue.local", password="Workblue123!")
        self.guest.post("login", email=email, password=first)
        self.assertEqual(self.guest.get("bootstrap")["user"]["role"], "ADMIN")
        self.assertEqual(self.guest.get("bootstrap")["projects"], [])
        self.server.repository = PostgresRepository(dsn, lambda state: configure_admin(state, email, second))
        self.assertIsNone(self.guest.get("bootstrap")["user"])
        self.guest.post("login", expect=401, email=email, password=first)
        self.guest.post("login", email=email, password=second)

    def terms(self, web, project, base=None, reason="", scope="범위"):
        web.post("terms", id=project, baseVersion=base, scope=scope, outcome="작업 결과",
                 criteria="정리된 TXT", start=today(), due=today(), budget=15000, reason=reason)

    def detail(self, project, browser=None):
        return (browser or self.client).get("project/"+project)["project"]

    def test_collaboration_and_delivery(self):
        self.assertIn(b"stylesheet", self.guest.request("/"))
        for asset in ("app.js","styles.css","ui.js","views.js","workspace.js","other.js","forms.js","favicon.svg"):
            self.assertTrue(self.guest.request("/"+asset))
        self.assertEqual(len(self.guest.get("bootstrap")["projects"]), 6)
        p = self.client.post("project", title="현장 테스트", categories=["개발","기획"], skills=["React"],
                             description="설계와 구현", outcome="작업 결과", start=today(), due=today(), budget=15000)["id"]
        self.guest.post("proposal", expect=401, project=p, content="참여")
        body = dict(project=p, freelancer="freelancer", content="함께 진행하고 싶습니다.", requestId="proposal-1")
        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = [item["id"] for item in pool.map(lambda _: self.client.post("proposal", **body), range(2))]
        self.assertEqual(ids[0], ids[1])
        invite = ids[0]
        self.assertEqual(self.detail(p)["status"], "OPEN")
        self.freelancer.post("proposal", expect=409, project=p, content="교차 중복")
        other = Browser(self.server).role("mina")
        second = other.post("proposal", project=p, content="참여 제안합니다.")["id"]
        self.assertEqual(other.get("proposal/"+second)["direction"], "FREELANCER_TO_CLIENT")
        self.assertIn("seenAt", self.freelancer.get("proposal/"+invite))
        self.client.post("proposal-decision", expect=403, id=invite, decision="ACCEPT")
        self.freelancer.post("proposal-decision", id=invite, decision="ACCEPT")
        self.assertEqual(self.detail(p)["status"], "NEGOTIATING")
        self.client.post("proposal-decision", expect=409, id=second, decision="ACCEPT")
        self.terms(self.client,p)
        self.client.post("terms-decision", id=p, version=1, decision="CONSENT")
        self.assertEqual(self.detail(p)["status"], "NEGOTIATING")
        self.terms(self.freelancer,p,1,"범위 수정","수정 범위")
        self.client.post("terms-decision", expect=409, id=p, version=1, decision="CONSENT")
        self.assertEqual(self.detail(p)["terms"][-1]["consents"],{})
        self.client.post("terms-decision", id=p, version=2, decision="CONSENT")
        self.client.post("terms-decision", id=p, version=2, decision="REVOKE")
        self.freelancer.post("terms-decision", id=p, version=2, decision="CONSENT")
        self.assertEqual(self.detail(p)["status"], "NEGOTIATING")
        self.client.post("terms-decision", id=p, version=2, decision="CONSENT")
        self.assertEqual(self.detail(p)["status"], "IN_PROGRESS")
        self.assertEqual(other.get("proposal/"+second)["status"], "CLOSED")
        self.assertFalse(other.get("project/"+p)["private"])
        self.guest.get("project/"+p, expect=404)
        self.client.post("account-close", expect=409, decision="DEACTIVATE", password="Workblue123!", confirm=True)
        self.freelancer.post("progress", id=p, kind="진행 공유", body="구현 완료")
        self.terms(self.freelancer,p,2,"기준 변경","합의 변경 범위")
        self.assertEqual(self.detail(p)["agreed"],2)
        self.client.post("terms-decision", id=p, version=3, decision="CONSENT")
        self.freelancer.post("terms-decision", id=p, version=3, decision="CONSENT")
        self.assertEqual(self.detail(p)["agreed"],3)
        self.freelancer.post("deliverable", expect=400, id=p, baseVersion=0, description="파일 확인",
                             files=[dict(name="fake.png",content="dGVzdA==")])
        self.assertEqual(self.detail(p)["deliveries"],[])
        blob = "v1 자료".encode()
        file = dict(name="작업물.txt", content=base64.b64encode(blob).decode())
        payload = dict(id=p, baseVersion=0, description="파일 제출", files=[file], requestId="delivery-1")
        self.freelancer.post("deliverable", **payload)
        self.freelancer.post("deliverable", **payload)
        self.assertEqual(len(self.detail(p)["deliveries"]),1)
        attachment = self.detail(p)["deliveries"][0]["files"][0]["id"]
        self.assertEqual(self.client.get("file/"+attachment),blob)
        self.guest.get("file/"+attachment,expect=404)
        admin = Browser(self.server).role("admin")
        admin.get("file/"+attachment,expect=404)
        admin.post("review",expect=403,id=p,version=1,decision="APPROVE",confirm=True)
        row = next(item for item in admin.get("admin")["projects"] if item["id"]==p)
        self.assertTrue({"deliveries","terms","progress"}.isdisjoint(row))
        self.client.post("review",id=p,version=1,decision="REVISE",items="목록 보완",reason="요구사항")
        self.freelancer.post("deliverable",id=p,baseVersion=1,description="수정 내용",url="https://example.com/v2")
        self.client.post("review",expect=409,id=p,version=1,decision="APPROVE",confirm=True)
        self.client.post("review",id=p,version=2,decision="APPROVE",confirm=True)
        current = self.detail(p)
        self.assertEqual((current["status"],current["completedVersion"],current["agreed"]),("COMPLETED",2,3))
        self.assertEqual(current["deliveries"][0]["feedback"]["items"],"목록 보완")
        self.assertEqual(current["deliveries"][1]["revisionOf"],1)
        self.assertTrue(self.freelancer.get("bootstrap")["alerts"])
        self.server.repository = self.open_repository()
        self.assertEqual(self.detail(p)["status"],"COMPLETED")

    def test_deadlines_and_negotiation_privacy(self):
        p = "demo-1"
        first = self.freelancer.post("proposal",project=p,content="조건 확인")["id"]
        self.client.post("proposal-decision",id=first,decision="ACCEPT")
        self.terms(self.freelancer,p,scope="첫 후보 비공개 작업 범위")
        with self.server.repository.transaction() as (state, _):
            state["projects"][p]["terms"][-1]["expires"] = now()
        self.assertEqual(self.detail(p)["status"],"OPEN")
        self.assertEqual(self.detail(p)["terms"][0]["status"],"EXPIRED")
        self.assertEqual(self.freelancer.get("proposal/"+first)["status"],"CLOSED")
        mina = Browser(self.server).role("mina")
        second = self.client.post("proposal",project=p,freelancer="mina",content="다른 후보")["id"]
        mina.post("proposal-decision",id=second,decision="ACCEPT")
        self.assertEqual(self.detail(p,mina)["terms"],[])
        self.terms(mina,p)
        mina.post("terms-decision",id=p,version=2,decision="CONSENT")
        self.client.post("terms-decision",id=p,version=2,decision="CONSENT")
        self.assertEqual([item["version"] for item in self.detail(p,mina)["terms"]],[2])
        p2 = "demo-2"
        last = self.freelancer.post("proposal",project=p2,content="기한 만료")["id"]
        with self.server.repository.transaction() as (state, _):
            state["proposals"][last]["expires"] = now()
        self.client.post("proposal-decision",expect=409,id=last,decision="ACCEPT")
        self.assertEqual(self.client.get("proposal/"+last)["status"],"EXPIRED")

    def test_moderation_and_account_lifecycle(self):
        admin = Browser(self.server).role("admin")
        p = "demo-3"
        proposal = self.freelancer.post("proposal",project=p,content="참여하고 싶습니다.")["id"]
        self.client.post("proposal-decision",id=proposal,decision="ACCEPT")
        self.terms(self.client,p)
        for party in (self.client,self.freelancer):
            party.post("terms-decision",id=p,version=1,decision="CONSENT")
        admin.post("moderate",id="freelancer",decision="SUSPEND",reason="테스트 운영 제재")
        self.assertEqual(self.detail(p)["status"],"ON_HOLD")
        self.assertIsNone(self.freelancer.get("bootstrap")["user"])
        self.client.post("progress",expect=409,id=p,kind="질문",body="보류 중")
        admin.post("moderate",id="freelancer",decision="LIFT",reason="정상 복구")
        self.freelancer.role("freelancer")
        self.assertEqual(self.detail(p)["status"],"IN_PROGRESS")
        self.client.post("termination",id=p,decision="REQUEST",reason="업무 종료 합의")
        ending = self.detail(p)["terminations"][-1]["id"]
        self.client.post("termination",expect=403,id=p,decision="ACCEPT",terminationTime=ending)
        self.freelancer.post("termination",id=p,decision="ACCEPT",terminationTime=ending)
        self.assertEqual(self.detail(p)["status"],"TERMINATED")
        post = self.freelancer.post("post",title="협업 일지",body="공개할 경험",public=True)["id"]
        evidence = dict(name="note.txt",content="dGVzdA==")
        report = self.client.post("report",type="post",target=post,reason="운영 확인 요청",files=[evidence])["id"]
        self.assertNotIn("files",next(r for r in admin.get("admin")["reports"] if r["id"]==report))
        admin.post("moderate",id=report,decision="INVESTIGATING",reason="근거 확인")
        file = next(r for r in admin.get("admin")["reports"] if r["id"]==report)["files"][0]
        self.assertEqual(admin.get("file/"+file["id"]),b"test")
        self.client.get("file/"+file["id"],expect=404)
        admin.post("moderate",id=post,decision="HIDE",reason="노출 잠정 중지")
        admin.post("moderate",id=report,decision="RESOLVED",reason="운영 숨김 처리")
        self.assertEqual(self.client.get("bootstrap")["reports"][0]["status"],"RESOLVED")
        self.assertNotIn(post,[x["id"] for x in self.guest.get("bootstrap")["posts"]])
        self.freelancer.post("account-close",decision="DEACTIVATE",password="Workblue123!",confirm=True)
        self.freelancer.post("login",expect=403,email="freelancer@workblue.local",password="Workblue123!")
        self.freelancer.post("recover",email="freelancer@workblue.local",password="Workblue123!",confirm=True)
        self.assertEqual(self.freelancer.get("bootstrap")["user"]["status"],"ACTIVE")
        self.assertNotIn(post,[x["id"] for x in self.guest.get("bootstrap")["posts"]])
        self.freelancer.post("account-close",decision="DELETE",password="Workblue123!",confirm=True)
        self.assertEqual(self.client.get("project/"+p)["names"]["freelancer"],"탈퇴한 사용자")

    def test_public_visibility_and_signup(self):
        member = Browser(self.server)
        credentials = dict(email="new@example.com",password="my-password")
        member.post("signup",expect=400,role="ADMIN",name="테스트",**credentials)
        member.post("signup",role="FREELANCER",name="테스트",**credentials)
        ident = member.get("bootstrap")["user"]["id"]
        details = dict(title="UI 디자이너",specialties=["디자인"],experience="UI 설계")
        member.post("profile",**details)
        self.assertNotIn(ident,[item["id"] for item in self.guest.get("bootstrap")["profiles"]])
        member.post("portfolio",title="공개 사례",description="작업 상세",public=True,url="https://example.com/")
        member.post("portfolio",title="비공개 사례",description="작업 상세",public=False,url="https://example.com/")
        member.post("profile",public=True,**details)
        profile = next(p for p in self.guest.get("bootstrap")["profiles"] if p["id"]==ident)
        self.assertEqual([item["title"] for item in profile["portfolios"]],["공개 사례"])
        post = member.post("post",title="개인 기록",body="비공개 기록")["id"]
        admin = Browser(self.server).role("admin")
        self.assertNotIn(post,[item["id"] for item in admin.get("admin")["posts"]])
        self.assertNotIn(post,[item["id"] for item in self.guest.get("bootstrap")["posts"]])
        self.assertIn(post,[item["id"] for item in member.get("bootstrap")["posts"]])

if __name__ == "__main__":
    unittest.main(verbosity=2)
