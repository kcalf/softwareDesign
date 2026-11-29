from domain.access import AccessControl as Access
from domain.accounts import AccountService
from domain.deliverables import attachments
from domain.model import add, flag, now, require, string

def post_visible(state, item, viewer):
    return item["status"] == "VISIBLE" and (item["owner"] == viewer or
        (item["public"] and state["users"][item["owner"]]["status"] == "ACTIVE"))

def profile_visible(state, item, viewer):
    return item["id"] == viewer or (item["public"] and state["users"][item["id"]]["status"] == "ACTIVE")

class CommunityService:
    def save(self, state, user, data):
        actor = Access.check(user)
        post = Access.get(state["posts"], data["id"]) if data.get("id") else None
        require(not post or post["owner"] == actor, "작성자만 게시물을 변경할 수 있습니다.", 403)
        if data.get("delete") is True:
            require(post and post["status"] != "DELETED" and flag(data, "confirm"), "삭제를 확인해 주세요.")
            post.update(status="DELETED", updated=now())
        else:
            require(not post or post["status"] == "VISIBLE", "현재 상태에서는 글을 수정할 수 없습니다.", 409)
            fields = dict(title=string(data, "title", "제목", 100), body=string(data, "body", "본문", 4000),
                          public=flag(data, "public"))
            if post:
                post.update(**fields, updated=now())
            else:
                post = add(state["posts"], owner=actor, status="VISIBLE", **fields)
        return post["id"]

class ModerationService:
    def __init__(self, projects):
        self.projects = projects

    def report(self, state, db, user, data, accessible):
        actor = Access.check(user)
        target_type, ident = data.get("type"), data.get("target")
        require(accessible(target_type, ident), "신고할 수 있는 대상을 선택해 주세요.", 404)
        existing = next((r for r in state["reports"].values() if r["reporter"] == actor and r["type"] == target_type and
                        r["target"] == ident and r["status"] in ("RECEIVED", "INVESTIGATING")), None)
        if existing:
            return existing["id"]
        evidence = attachments(db, data) if data.get("files") or data.get("url") else {"files": [], "url": ""}
        item = add(state["reports"], reporter=actor, type=target_type, target=ident, status="RECEIVED",
                   reason=string(data, "reason", "신고 사유", 2000), **evidence)
        return item["id"]

    @staticmethod
    def audit(state, actor, action, target, reason):
        add(state["audits"], actor=actor, action=action, target=target, reason=reason)

    def moderate(self, state, user, data):
        actor = Access.check(user, ("ADMIN",))
        action, ident = data.get("decision"), data.get("id")
        reason = string(data, "reason", "처리 사유", 2000)
        if action in ("SUSPEND", "LIFT"):
            target = Access.get(state["users"], ident)
            require(target["role"] != "ADMIN", "일반 사용자 계정만 처리할 수 있습니다.", 403)
            if action == "SUSPEND":
                require(target["status"] == "ACTIVE", "활성 계정만 이용정지할 수 있습니다.", 409)
                target.update(status="SUSPENDED", sanction=reason)
                AccountService.invalidate(state, ident)
                self.projects.apply_account_impact(state, ident, actor, reason, hold=True)
            else:
                require(target["status"] == "SUSPENDED", "이용정지 상태를 확인해 주세요.", 409)
                target.update(status="ACTIVE", sanction="")
                self.projects.lift_holds(state, ident, actor, reason)
                self.projects.notifications.send(state, ident, f"계정 이용정지가 해제되었습니다. {reason}", "settings")
        elif action in ("HIDE", "RESTORE"):
            target = Access.get(state["posts"], ident)
            require(target["status"] == ("VISIBLE" if action == "HIDE" else "HIDDEN"),
                    "게시물의 현재 상태를 확인해 주세요.", 409)
            target.update(status="HIDDEN" if action == "HIDE" else "VISIBLE", moderationReason=reason, updated=now())
            self.projects.notifications.send(state, target["owner"], f"게시물 운영 조치 · {reason}", "community")
        else:
            require(action in ("INVESTIGATING", "RESOLVED", "DISMISSED"), "신고 처리 상태를 선택해 주세요.")
            target = Access.get(state["reports"], ident)
            if action == "INVESTIGATING":
                require(target["status"] == "RECEIVED", "접수된 신고만 검토를 시작할 수 있습니다.", 409)
                target["handler"] = actor
            else:
                require(target["status"] == "INVESTIGATING" and target.get("handler") == actor,
                        "담당 관리자가 검토 중인 신고만 처리할 수 있습니다.", 409)
            target.update(status=action, result=reason, updated=now())
            self.projects.notifications.send(state, target["reporter"], "신고 처리 상태가 업데이트되었습니다.", "reports")
        self.audit(state, actor, action, ident, reason)
        return ident
