import {badge,button,category,dateShort,empty,fileLinks,h,icon,label,navButton,panel,stamp,tags,title,won} from "./ui.js";
const active = ["IN_PROGRESS", "REVIEW", "REVISION"];
const namesFor = (names, ident) => h(names[ident] || (ident ? "참여자" : "시스템"));
const formatDate = (date) => h(date || "—");

function facts(project, names, partner, isPrivate) {
  return `<dl class="facts"><dt>의뢰자</dt><dd>${namesFor(names,project.owner)}</dd>${isPrivate && partner ? `<dt>프리랜서</dt><dd>${namesFor(names,partner)}</dd>` : ""}
    <dt>분야</dt><dd>${h((project.categories || [project.category]).join(" · "))}</dd><dt>예산</dt><dd>${won(project.budget)}</dd>
    <dt>시작일</dt><dd>${formatDate(project.start)}</dd><dt>제출 기한</dt><dd>${formatDate(project.due)}</dd></dl>`;
}

export function projectView(data, detail, tab = "overview") {
  const {project: p, names, partner} = detail;
  const user = data.user;
  const own = p.owner === user?.id;
  const isPrivate = detail.private;
  const base = "project/"+p.id;
  const nextAction = ({
    NEGOTIATING: "최신 조건을 확인하고 각자 동의하면 협업이 시작됩니다.",
    IN_PROGRESS: "합의한 작업을 진행하고 결과물을 제출하세요.",
    REVIEW: "최신 결과물을 검토하고 수정 요청 또는 완료를 선택하세요.",
    REVISION: "수정 요청을 확인하고 새 버전으로 제출하세요.",
    ON_HOLD: "운영 보류 상태입니다. 기존 기록을 조회할 수 있습니다.",
    COMPLETED: "결과물 승인과 프로젝트 완료가 기록되었습니다."
  })[p.status];
  const exploreBack = isPrivate && user ? "mine" : "explore";
  const isAlreadyProposed = data.proposals.some(item => item.project === p.id && ["PENDING","NEGOTIATING"].includes(item.status));
  const actions = (own && p.status === "OPEN" ? button("공고 편집","edit-project","outline") : "") +
    (p.status === "OPEN" && !own && !isAlreadyProposed ?
      user?.role === "FREELANCER" ? button("참여 제안","apply") : !user ? button("로그인하고 참여 제안","login") : "" : "");
  const tabs = [["overview","개요"],["terms","협업 조건"],["progress","진행 기록"],["deliverables","결과물"]];
  return `${navButton(isPrivate && user ? "내 프로젝트" : "프로젝트 탐색",exploreBack,"quiet")}
    <section class="detail-header"><div class="card-top">${category(p.category)}${badge(p.status)}</div>${title(p.title,nextAction || "",actions)}</section>
    ${isPrivate ? `<nav class="tabs" aria-label="프로젝트 작업공간">${tabs.map(([id, text])=> `<a class="${id === tab ? "active" : ""}" href="#/${h(base+"/"+id)}" ${id === tab ? 'aria-current="page"' : ""}>${text}</a>`).join("")}</nav>` : ""}
    ${!isPrivate || tab === "overview" ? overview(data, detail, own) : tab === "terms" ? terms(detail, user) :
      tab === "progress" ? progress(detail, user) : tab === "deliverables" ? deliveries(detail, user, data.serverTime) :
      empty("요청한 작업공간 탭을 찾을 수 없습니다.")}`;
}

function overview(data, context, own) {
  const {project: p,names,partner} = context;
  const agreed = p.terms?.find(item => item.version === p.agreed);
  const summary = agreed ? {...p, ...agreed} : p;
  const canReport = data.user && !own && data.user.role !== "ADMIN";
  const affected = p.status === "ON_HOLD" && p.history?.findLast(row=>row.status === "ON_HOLD");
  return `<div class="split"><div class="stack"><section class="panel padded"><h2>작업 내용</h2><p class="pre">${h(agreed?.scope || p.description)}</p>${tags(p.skills)}</section>
    <section class="panel padded"><h2>기대 결과</h2><p class="pre">${h(summary.outcome)}</p>${agreed ? `<h3>제출 기준</h3><p class="pre">${h(agreed.criteria)}</p>` : ""}</section>
    ${affected ? `<p class="notice">보류 사유 · ${h(affected.reason)}</p>` : ""}
    ${context.private && own && ["OPEN","NEGOTIATING"].includes(p.status) ? button("프로젝트 취소","cancel-project","danger-quiet") : ""}
    ${canReport ? `<div class="actions">${button("프로젝트 신고","report:project:"+p.id,"quiet","flag")}${button("의뢰자 신고","report:user:"+p.owner,"quiet","flag")}</div>` : ""}</div>
    <aside><section class="panel padded"><h2>프로젝트 정보</h2>${facts(summary,names,partner,context.private)}</section></aside></div>`;
}

function termCard(item, isCurrent, names, people) {
  return `<article class="version-card"><div class="card-top"><h3>조건 v${item.version} ${isCurrent ? '<span class="badge blue">적용 중</span>' : ""}</h3>${badge(item.status)}</div>
    <p class="muted">${namesFor(names,item.author)} · ${stamp(item.time)} ${item.status === "PENDING" ? " · 동의 기한 " + stamp(item.expires) : ""}</p>
    <dl class="facts terms-facts"><dt>작업 범위</dt><dd>${h(item.scope)}</dd><dt>기대 결과</dt><dd>${h(item.outcome)}</dd><dt>제출 기준</dt><dd>${h(item.criteria)}</dd>
      <dt>일정</dt><dd>${formatDate(item.start)} – ${formatDate(item.due)}</dd><dt>예산</dt><dd>${won(item.budget)}</dd>
      ${item.reason ? `<dt>작성 사유</dt><dd>${h(item.reason)}</dd>` : ""}</dl>
    ${item.status === "PENDING" ? `<div class="consents">${people.filter(Boolean).map(person=> `<span>${namesFor(names,person)} ${item.consents[person] ? '<b>동의 완료</b>' : '<small>동의 대기</small>'}</span>`).join("")}</div>` : ""}
    ${item.decisions.length ? `<details><summary>결정 이력</summary><ul class="compact">${item.decisions.map(row=> `<li>${namesFor(names,row.actor)} · ${h(label(row.action))} · ${stamp(row.time)}</li>`).join("")}</ul></details>` : ""}</article>`;
}

function terms({project: p,names,partner}, user) {
  const item = p.terms.at(-1);
  const pending = item?.status === "PENDING" ? item : null;
  const agreed = p.terms.find((term)=>term.version===p.agreed);
  const initial = p.status === "NEGOTIATING";
  const available = initial || active.includes(p.status);
  const people = [p.owner, partner];
  const controls = available && pending
    ? (pending.consents[user.id] ? button("내 동의 철회","term-revoke","outline") : button("최신 조건에 동의","term-consent")) +
    (!initial ? (pending.author === user.id ? button("변경안 철회","term-withdraw","danger-quiet") : button("변경안 거절","term-reject","outline")) : "") : "";
  return `<div class="stack">${p.status === "ON_HOLD" ? '<p class="notice">보류 상태에서는 조건을 변경할 수 없습니다.</p>' : ""}
    ${initial && !pending ? `<p class="notice">첫 조건 등록 기한 · ${stamp(p.negotiationDue)}</p>` : ""}
    ${panel("협업 조건", `<div class="panel-body stack">
      ${pending ? `${termCard(pending,false,names,people)}<div class="actions">${controls}</div>` : ""}
      ${agreed ? termCard(agreed,true,names,people) : ""}
      ${!pending && !agreed ? empty("협업 조건이 아직 없습니다.",initial ? "작업 범위와 결과물의 제출 기준을 작성해 주세요." : "") : ""}</div>`,
      available ? button(initial && !pending ? "조건 작성" : "새 조건 제안","terms-edit","primary","plus") : "")}
    ${p.terms.some(term=>term !== pending && term !== agreed) ? panel("이전 조건 버전",`<div class="panel-body stack">${[...p.terms].reverse().filter(term=>term !== pending && term !== agreed).map(term=>termCard(term,false,names,people)).join("")}</div>`) : ""}
    ${initial ? button("최초 조율 종료","term-end","danger-quiet") : ""}</div>`;
}

function progress({project: p,names}, user) {
  const pending = p.terminations.at(-1);
  const editable = active.includes(p.status);
  const canEnd = editable ? pending?.status === "PENDING" ?
    pending.author === user.id ? button("종료 요청 철회","end-withdraw","outline") :
    button("종료에 동의","end-accept","danger")+" "+button("거절","end-reject","outline") :
    button("중도 종료 요청","end-request","danger-quiet") : "";
  return `<div class="split"><div class="stack">${panel("작업 진행 기록",p.progress.length ? [...p.progress].reverse().map(item => `<article class="list-row"><div><h3>${h(item.kind)}</h3><p class="pre">${h(item.body)}</p><small>${namesFor(names,item.author)} · ${stamp(item.time)}</small></div></article>`).join("") :
    empty("진행 기록이 아직 없습니다.","진행 상황, 질문과 답변, 참고 정보를 남길 수 있어요."),editable ? button("기록 추가","progress-add","primary","plus") : "")}
    ${panel("중도 종료",`<div class="panel-body stack">${p.terminations.length ? [...p.terminations].reverse().map(item=> `<article class="version-card"><div class="card-top"><h3>${namesFor(names,item.author)}</h3>${badge(item.status)}</div><p class="pre">${h(item.reason)}</p><small>요청 ${stamp(item.time)} · 응답 기한 ${stamp(item.expires)}</small></article>`).join("") : "<p>종료 요청이 없습니다.</p>"}<div class="actions">${canEnd}</div></div>`)}</div>
    ${panel("프로젝트 타임라인",p.history.length ? `<ol class="timeline">${[...p.history].reverse().map(item => `<li><strong>${item.status ? h(label(item.status)) : h(item.action)}</strong><span>${namesFor(names,item.actor)} · ${stamp(item.time)}</span>${item.reason ? `<p>${h(item.reason)}</p>` : ""}</li>`).join("")}</ol>` : empty("기록이 아직 없습니다."))}</div>`;
}

function deliveries({project: p,names}, user, now) {
  const latest = p.deliveries.at(-1);
  const canSubmit = user.role === "FREELANCER" && ["IN_PROGRESS","REVISION"].includes(p.status);
  const canReview = user.role === "CLIENT" && p.status === "REVIEW";
  const agreed = p.terms.find((item)=>item.version === p.agreed);
  const currentDate = new Date((now+32400)*1000).toISOString().slice(0,10);
  const pastDue = canSubmit && agreed && currentDate > agreed.due;
  const delayed = (p.status === "REVIEW" && now >= (latest?.time ?? now)+259200) ||
    (p.status === "REVISION" && now >= (latest?.feedback?.time ?? now)+259200);
  return `<div class="split">${panel("결과물 제출 이력",`<div class="panel-body stack">${delayed ? '<p class="notice">응답 대기가 72시간을 넘었습니다.</p>' : ""}
    ${pastDue ? '<p class="notice">제출 기한이 지났습니다. 지금도 제출할 수 있습니다.</p>' : ""}
    ${p.deliveries.length ? [...p.deliveries].reverse().map(item=> `<article class="version-card"><div class="card-top"><h3>결과물 v${item.version} ${item === latest ? '<span class="badge blue">최신</span>' : ""}</h3>${badge(item.status)}</div>
    <p class="pre">${h(item.description)}</p>${fileLinks(item)}
    <p class="muted">${namesFor(names,item.author)} · ${stamp(item.time)} · 조건 v${item.agreement}${item.revisionOf ? " · v"+item.revisionOf+" 수정본" : ""}${item.late ? " · 기한 이후 제출" : ""}</p>
    ${item.feedback ? `<div class="feedback"><strong>수정 요청</strong><p class="pre">${h(item.feedback.items)}</p><small>${h(item.feedback.reason)} · ${stamp(item.feedback.time)}</small></div>` : ""}
    ${item === latest && canReview ? `<div class="actions">${button("수정 요청","request-revision","outline")}${button("승인 및 완료","approve")}</div>` : ""}</article>`).join("") : empty("제출된 결과물이 없습니다.")}
    </div>`,canSubmit ? button(latest ? "수정본 재제출" : "결과물 제출","deliverable","primary","plus") : "")}
    ${panel("제출 기준",agreed ? `<div class="panel-body"><p class="pre">${h(agreed.criteria)}</p><dl class="facts"><dt>합의 버전</dt><dd>v${agreed.version}</dd><dt>제출 기한</dt><dd>${formatDate(agreed.due)}</dd>${p.completedAt ? `<dt>완료 시각</dt><dd>${stamp(p.completedAt)}</dd>` : ""}</dl></div>` : empty("확정된 합의가 없습니다."))}</div>`;
}
