import re
import secrets

from data.repository import password_hash, verify_password
from domain.access import AccessControl as Access
from domain.deliverables import attachments
from domain.model import BUSINESS, add, flag, now, require, string, tags

SESSION_LIFETIME = 86400 * 7

def configure_admin(state, email, password):
    users = state["users"]
    if any(user.get("email") == email for ident, user in users.items() if ident != "admin"):
        raise ValueError("WORKBLUE_ADMIN_EMAIL is already registered.")
    admin = users.get("admin")
    if admin and admin["email"] == email and verify_password(password, admin["password"]):
        return
    users["admin"] = dict(id="admin", name="운영팀", email=email, role="ADMIN", status="ACTIVE",
                          password=password_hash(password), created=admin["created"] if admin else now())
    AccountService.invalidate(state, "admin")

def public_user(user):
    return {key: user[key] for key in ("id", "name", "role")}

def me(user):
    return {**public_user(user), "email": user["email"], "status": user["status"]} if user else None

def current_user(state, token):
    session = state["sessions"].get(token)
    if session and session["expires"] > now():
        user = state["users"].get(session["user"])
        if user and user["status"] == "ACTIVE":
            return user
    return None

class AccountService:
    def __init__(self, projects):
        self.projects = projects

    @staticmethod
    def credentials(data):
        email = string(data, "email", "이메일", 254).lower()
        require(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), "이메일 형식을 확인해 주세요.")
        return email, string(data, "password", "비밀번호", 64, 8)

    def authenticate(self, state, action, data, token):
        if action == "logout":
            state["sessions"].pop(token, None)
            return None
        email, password = self.credentials(data)
        user = next((u for u in state["users"].values() if u.get("email") == email), None)
        if action == "signup":
            require(user is None, "이미 등록된 이메일입니다.", 409)
            require(data.get("role") in BUSINESS, "가입 역할을 선택해 주세요.")
            user = add(state["users"], name=string(data, "name", "표시 이름", 20, 2), email=email,
                       password=password_hash(password), role=data["role"], status="ACTIVE")
        else:
            require(user and verify_password(password, user["password"]), "이메일 또는 비밀번호를 확인해 주세요.", 401)
            if action == "recover":
                require(user["status"] == "INACTIVE" and flag(data, "confirm"), "비활성 계정의 복구 동의를 확인해 주세요.", 403)
                user["status"] = "ACTIVE"
            reason = user.get("sanction", "")
            require(user["status"] == "ACTIVE",
                    f"이용정지 계정입니다. {reason} 운영자가 해제한 뒤 이용할 수 있습니다." if user["status"] == "SUSPENDED"
                    else "비활성 계정입니다. 로그인 화면에서 계정을 복구해 주세요.", 403)
        state["sessions"].pop(token, None)
        token = secrets.token_urlsafe(32)
        state["sessions"][token] = dict(user=user["id"], expires=now()+SESSION_LIFETIME)
        return token

    @staticmethod
    def invalidate(state, ident):
        for token in list(state["sessions"]):
            if state["sessions"][token]["user"] == ident:
                del state["sessions"][token]

    def impact(self, state, user):
        ident = Access.check(user)
        impact = self.projects.account_impact(state, ident)
        return {key: [{"id": item["id"], "title": item["title"] if "title" in item else
                       state["projects"][item["project"]]["title"]} for item in items] for key, items in impact.items()}

    def close(self, state, db, user, data):
        ident = Access.check(user)
        decision = data.get("decision")
        require(decision in ("DEACTIVATE", "DELETE"), "계정 처리 유형을 선택해 주세요.")
        require(flag(data, "confirm") and verify_password(string(data, "password", "비밀번호", 64, 8), user["password"]),
                "비밀번호와 최종 동의를 확인해 주세요.", 403)
        require(not self.projects.account_impact(state, ident)["active"],
                "진행·검토·수정·보류 중인 협업을 먼저 완료하거나 중도 종료해 주세요.", 409)
        self.projects.apply_account_impact(state, ident, ident, "계정 비활성화" if decision == "DEACTIVATE" else "회원 탈퇴")
        user["status"] = "INACTIVE" if decision == "DEACTIVATE" else "DELETED"
        self.invalidate(state, ident)
        if decision == "DELETE":
            user["name"] = "탈퇴한 사용자"
            user.pop("email")
            user.pop("password")
            state["profiles"].pop(ident, None)
            for item_id, item in list(state["portfolios"].items()):
                if item["owner"] == ident:
                    for file in item["files"]:
                        db.delete(file["id"])
                    del state["portfolios"][item_id]
        return ident

    def save_profile(self, state, user, data):
        ident = Access.check(user, ("FREELANCER",))
        state["profiles"][ident] = dict(id=ident, title=string(data, "title", "프로필 직함", 60, 0) or "프리랜서",
            experience=string(data, "experience", "경험", 2000), specialties=tags(data, "specialties"), public=flag(data, "public"))
        return ident

    def portfolio(self, state, db, user, data):
        ident = Access.check(user, ("FREELANCER",))
        require(ident in state["profiles"], "프로필을 먼저 저장해 주세요.", 409)
        item = Access.get(state["portfolios"], data["id"]) if data.get("id") else None
        require(not item or item["owner"] == ident, "작성자만 작업 사례를 변경할 수 있습니다.", 403)
        if data.get("delete") is True:
            require(item and flag(data, "confirm"), "삭제를 확인해 주세요.")
            for file in item["files"]:
                db.delete(file["id"])
            del state["portfolios"][item["id"]]
            return ident
        retain = item["files"] if item and not flag(data, "replaceFiles") else []
        values = dict(owner=ident, title=string(data, "title", "작업명", 100), public=flag(data, "public"),
                      description=string(data, "description", "설명", 2000), **attachments(db, data, retain))
        if item:
            if flag(data, "replaceFiles"):
                for file in item["files"]:
                    db.delete(file["id"])
            item.update(values)
        else:
            add(state["portfolios"], **values)
        return ident
