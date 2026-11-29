import hashlib
import json
import re

from data.external import MockNotificationGateway
from domain.access import AccessControl as Access
from domain.accounts import AccountService, current_user, me, public_user
from domain.community import CommunityService, ModerationService, post_visible, profile_visible
from domain.deliverables import DeliverableService
from domain.matching import CollaborationService, MatchingService
from domain.model import BUSINESS, CATEGORIES, DomainError, now, require
from domain.projects import NotificationService, ProjectService

PUBLIC_PROJECT = ("id", "title", "description", "outcome", "owner", "category", "categories",
                  "skills", "status", "budget", "start", "due", "created", "updated")

class Workspace:
    def __init__(self):
        self.projects = ProjectService(NotificationService(MockNotificationGateway()))
        self.accounts = AccountService(self.projects)
        self.matching = MatchingService(self.projects)
        self.collaboration = CollaborationService(self.projects)
        self.deliverables = DeliverableService(self.projects)
        self.community = CommunityService()
        self.moderation = ModerationService(self.projects)

    @staticmethod
    def project_access(state, project, viewer):
        if not viewer:
            return False
        selected = state["proposals"].get(project.get("selected"), {})
        return viewer in Access.parties(project) or (project["status"] == "NEGOTIATING"
                                                     and viewer == selected.get("freelancer"))

    def bootstrap(self, state, user):
        viewer = user["id"] if user else None
        projects, mine, profiles, posts, proposals, names = [], [], [], [], [], {}
        for project in state["projects"].values():
            summary = {key: value for key, value in project.items() if key in PUBLIC_PROJECT}
            if project["status"] == "OPEN" and state["users"][project["owner"]]["status"] == "ACTIVE":
                projects.append(summary)
                names[project["owner"]] = state["users"][project["owner"]]["name"]
            if self.project_access(state, project, viewer):
                mine.append(summary)
        for proposal in state["proposals"].values():
            if viewer in (proposal["client"], proposal["freelancer"]):
                project = state["projects"][proposal["project"]]
                proposals.append({**proposal, "projectTitle": project["title"],
                                  "senderName": state["users"][proposal["sender"]]["name"],
                                  "receiverName": state["users"][proposal["receiver"]]["name"]})
                if not any(item["id"] == project["id"] for item in mine):
                    mine.append({key: value for key, value in project.items() if key in PUBLIC_PROJECT})
        for item in state["profiles"].values():
            if not profile_visible(state, item, viewer):
                continue
            portfolios = [p for p in state["portfolios"].values() if p["owner"] == item["id"]
                          and (p["public"] or viewer == item["id"])]
            profiles.append({**item, "name": state["users"][item["id"]]["name"], "portfolios": portfolios})
        for item in state["posts"].values():
            if post_visible(state, item, viewer):
                posts.append({**item, "name": state["users"][item["owner"]]["name"]})
        return dict(user=me(user), projects=projects, mine=mine, profiles=profiles, posts=posts,
                    proposals=proposals, categories=CATEGORIES, ownerNames=names, serverTime=now(),
                    alerts=[a for a in state["notifications"].values() if a["recipient"] == viewer],
                    reports=[{key: v for key, v in report.items() if key not in ("files", "url", "reporter")}
                             for report in state["reports"].values() if report["reporter"] == viewer])

    def detail(self, state, user, ident):
        project = self.projects.get(state, ident)
        viewer = user["id"] if user else None
        if not self.project_access(state, project, viewer):
            proposed = viewer and any(p["project"] == ident and viewer in (p["client"], p["freelancer"])
                                      for p in state["proposals"].values())
            require(project["status"] == "OPEN" or proposed, "프로젝트의 공개 정보만 조회할 수 있습니다.", 404)
            return dict(project={key: v for key, v in project.items() if key in PUBLIC_PROJECT}, private=False,
                        names={project["owner"]: state["users"][project["owner"]]["name"]})
        selected = state["proposals"].get(project.get("selected")) if project["status"] == "NEGOTIATING" else None
        result = dict(project)
        if viewer != project["owner"]:
            result["terms"] = [term for term in project["terms"] if term.get("proposal") == project.get("selected")]
            result["history"] = [row for row in project["history"] if row.get("proposal") == project.get("selected")]
        people = set(Access.parties(project)) | {project["owner"]}
        if selected:
            people.add(selected["freelancer"])
        people.update(entry["actor"] for entry in result["history"] if entry.get("actor"))
        return dict(project=result, private=True, partner=selected["freelancer"] if selected else project.get("freelancer"),
                    names={person: state["users"][person]["name"] for person in people})

    def admin(self, state, user):
        viewer = Access.check(user, ("ADMIN",))
        reported_posts = {r["target"] for r in state["reports"].values() if r["type"] == "post"}
        def report_view(report):
            keys = ("files", "url") if report.get("handler") != viewer else ()
            return {key: value for key, value in report.items() if key not in keys}
        return dict(users=[{**public_user(u), "status": u["status"],
                            "projects": sum(u["id"] in Access.parties(p) for p in state["projects"].values())}
                           for u in state["users"].values()],
                    projects=[{k: p.get(k) for k in ("id", "title", "owner", "freelancer", "status", "updated")} |
                              {"reports": sum(r["type"] == "project" and r["target"] == p["id"] for r in state["reports"].values())}
                              for p in state["projects"].values()],
                    posts=[p for p in state["posts"].values() if p["id"] in reported_posts or
                           (p["public"] and p["status"] != "DELETED")],
                    reports=[report_view(r) for r in state["reports"].values()],
                    audits=list(state["audits"].values()))

    def file(self, state, user, ident):
        viewer = user["id"] if user else None
        for item in state["portfolios"].values():
            profile = state["profiles"].get(item["owner"])
            if profile and profile_visible(state, profile, viewer) and (item["public"] or item["owner"] == viewer):
                for file in item["files"]:
                    if file["id"] == ident:
                        return file
        if viewer:
            for project in state["projects"].values():
                if viewer in Access.parties(project):
                    for item in project["deliveries"]:
                        for file in item["files"]:
                            if file["id"] == ident:
                                return file
            for report in state["reports"].values():
                if viewer == report.get("handler"):
                    for file in report["files"]:
                        if file["id"] == ident:
                            return file
        raise DomainError("파일을 찾을 수 없거나 열람 권한이 없습니다.", 404)

    def change(self, state, db, user, action, data):
        for key in ("id", "project", "freelancer", "target"):
            require(data.get(key) is None or isinstance(data[key], str), "요청 대상 형식을 확인해 주세요.")
        actor = Access.check(user, ("ADMIN",) if action == "moderate" else
                             None if action == "read-alerts" else BUSINESS)
        key = data.get("requestId")
        signature = None
        if key is not None:
            require(isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9-]{1,80}", key), "요청 ID를 확인해 주세요.")
            key = f"{actor}:{action}:{key}"
            signature = hashlib.sha256(json.dumps({k: v for k, v in data.items() if k != "requestId"},
                                                 sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            item = state["requests"].get(key)
            if item:
                require(signature == item["signature"], "같은 요청 ID에 다른 내용을 사용할 수 없습니다.", 409)
                return item["result"]
        if action == "read-alerts":
            for item in state["notifications"].values():
                if item["recipient"] == actor:
                    item["read"] = True
            result = actor
        elif action == "report":
            def accessible(kind, ident):
                if kind == "project":
                    project = state["projects"].get(ident)
                    return project and (project["status"] == "OPEN" or self.project_access(state, project, actor))
                if kind == "user":
                    item = state["profiles"].get(ident)
                    if actor == ident:
                        return False
                    if item and profile_visible(state, item, actor):
                        return True
                    return any(p["owner"] == ident and
                               (p["status"] == "OPEN" or self.project_access(state, p, actor))
                               for p in state["projects"].values())
                if kind == "post":
                    item = state["posts"].get(ident)
                    return item and item["owner"] != actor and post_visible(state, item, actor)
                return False
            result = self.moderation.report(state, db, user, data, accessible)
        else:
            storage_actions = {"account-close": self.accounts.close, "portfolio": self.accounts.portfolio,
                               "deliverable": self.deliverables.submit}
            standard_actions = {"project": self.projects.save, "cancel": self.projects.cancel,
                                "progress": self.projects.progress, "termination": self.projects.terminate,
                                "proposal": self.matching.add, "proposal-decision": self.matching.respond,
                                "terms": self.collaboration.save, "terms-decision": self.collaboration.decide,
                                "review": self.deliverables.review, "profile": self.accounts.save_profile,
                                "post": self.community.save, "moderate": self.moderation.moderate}
            if action in storage_actions:
                result = storage_actions[action](state, db, user, data)
            else:
                handler = standard_actions.get(action)
                require(handler, "지원하지 않는 요청입니다.", 404)
                result = handler(state, user, data)
        if key:
            state["requests"][key] = dict(signature=signature, result=result)
        return result
