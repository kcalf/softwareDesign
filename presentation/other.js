import {avatar,badge,button,empty,fileLinks,h,icon,label,navButton,panel,stamp,title} from "./ui.js";

export function community(data, mode = "all") {
  const author = data.user && data.user.role !== "ADMIN";
  const items = data.posts.filter(post=>mode === "mine" ? post.owner === data.user?.id : post.public)
    .sort((a,b)=>b.created-a.created);
  return `${title("커뮤니티","협업 경험과 작업 이야기를 공유하세요.", author ? button("게시물 작성","new-post","primary","plus") : "")}
    ${author ? `<nav class="tabs"><a href="#/community" class="${mode === "all" ? "active" : ""}">공개 게시물</a><a href="#/community/mine" class="${mode === "mine" ? "active" : ""}">내 게시물</a></nav>` : ""}
    ${items.length ? `<section class="panel">${items.map(post=> `<a class="list-row clickable" href="#/community/${h(post.id)}"><div class="row-leading">${avatar(post.name)}<div><h3>${h(post.title)}</h3><p>${h(post.name)} · ${stamp(post.created)}</p></div></div><div class="row-end">${!post.public ? '<span class="badge neutral">비공개</span>' : ""}${icon("chevron")}</div></a>`).join("")}</section>` : empty("게시물이 없습니다.")}`;
}
export function postView(data, post) {
  const own = post.owner === data.user?.id;
  return `${navButton("커뮤니티",own && !post.public ? "community/mine" : "community","quiet")}
    ${title(post.title,post.name+" · "+stamp(post.created),own ? button("편집","edit-post","outline") : "")}
    <article class="panel padded"><p class="pre">${h(post.body)}</p>
    ${post.updated ? `<small class="muted">수정 ${stamp(post.updated)}</small>` : ""}</article>
    <div class="actions spaced">${own ? button("게시물 삭제","delete-post","danger-quiet") :
        data.user && data.user.role !== "ADMIN" ? button("신고","report:post:"+post.id,"quiet","flag") : ""}</div>`;
}
export function alerts(data) {
  const items = [...data.alerts].sort((a,b)=>b.created-a.created);
  return `${title("알림","제안, 협업 및 검토에 관한 업데이트를 확인하세요.",items.some(item=>!item.read) ? button("모두 읽음","read-alerts","outline") : "")}
    ${items.length ? `<section class="panel">${items.map(item=> `<a class="list-row clickable" href="#/${h(item.path)}"><div class="row-leading">${icon("bell")}<div><h3>${h(item.message)}</h3><p>${stamp(item.created)}</p></div></div>${!item.read ? '<span class="badge blue">새 알림</span>' : ""}</a>`).join("")}</section>` : empty("새 소식이 아직 없습니다.")}`;
}
export function settings(data) {
  const user = data.user;
  const current = data.profiles.find(profile=>profile.id === user.id);
  return `${title("계정 설정","내 계정과 공개 정보를 관리하세요.")}
    <div class="split"><div class="stack"><section class="panel padded"><div class="row-leading">${avatar(user.name)}<div><h2>${h(user.name)}</h2><p>${h(user.email)}</p></div>${badge(user.role)}</div></section>
    ${user.role === "FREELANCER" ? panel("프리랜서 프로필",`<div class="panel-body"><p>${current ? (current.public ? "공개 설정됨" : "비공개 설정됨") : "전문 분야와 경험을 등록하세요."}</p></div>`,
      current ? navButton("내 프로필","people/"+user.id,"outline") : button("프로필 등록","profile","primary")) : ""}</div>
    <aside class="stack">${user.role !== "ADMIN" ? panel("계정 관리",`<div class="panel-body stack"><p>진행 중인 협업이 있으면 계정을 변경하기 전에 협업을 완료하거나 종료해야 합니다.</p><div class="actions">${button("비활성화","deactivate","outline")}${button("회원 탈퇴","delete-account","danger-quiet")}</div></div>`) : ""}
    ${panel("로그인",`<div class="panel-body">${button("로그아웃","logout","outline")}</div>`)}</aside></div>`;
}
export function reports(data) {
  return `${title("내 신고","접수 번호와 운영팀의 처리 결과를 확인하세요.")}
  ${data.reports.length ? `<section class="panel">${[...data.reports].reverse().map(item=>`<article class="list-row"><div><h3>신고 ${h(item.id.slice(0,8))}</h3><p>${h(item.reason)} · ${stamp(item.created)}</p>${item.result ? `<p>처리 내용 · ${h(item.result)}</p>` : ""}</div>${badge(item.status)}</article>`).join("")}</section>` : empty("접수한 신고가 없습니다.")}`;
}
const typeLabel = {user:"사용자",project:"프로젝트",post:"게시물"};

export function admin(data, page = "projects") {
  const sections = {projects:"프로젝트", users:"사용자", reports:"신고", posts:"게시물", audits:"운영 이력"};
  const rows = {
    projects: data.projects.map(item=>`<tr><td><strong>${h(item.title)}</strong><small>${h(item.id)}</small></td><td>${h(item.owner)} / ${h(item.freelancer || "—")}</td><td>${badge(item.status)}</td><td>${stamp(item.updated)}</td><td>${item.reports}</td></tr>`),
    users: data.users.map(item=>`<tr><td><strong>${h(item.name)}</strong><small>${h(item.id)}</small></td><td>${h(label(item.role))}</td><td>${badge(item.status)}</td><td>${item.projects}</td><td>
       ${item.role !== "ADMIN" && ["ACTIVE","SUSPENDED"].includes(item.status) ? button(item.status === "ACTIVE" ? "이용정지" : "정지 해제", "moderate:"+(item.status === "ACTIVE" ? "SUSPEND" : "LIFT")+":"+item.id,"outline") : "—"}</td></tr>`),
    reports: [...data.reports].reverse().map(item=>`<tr><td><strong>${h(item.id.slice(0,8))}</strong><small>${h(typeLabel[item.type])} · ${h(item.target)}</small></td>
       <td><span class="pre">${h(item.reason)}</span>${fileLinks(item)}${item.result ? `<small>${h(item.result)}</small>` : ""}</td><td>${badge(item.status)}</td><td>${stamp(item.created)}</td><td>
       ${item.status === "RECEIVED" ? button("검토 시작","moderate:INVESTIGATING:"+item.id,"outline") :
        item.status === "INVESTIGATING" ? `<div class="actions">${button("처리 완료","moderate:RESOLVED:"+item.id,"outline")}${button("반려","moderate:DISMISSED:"+item.id,"outline")}</div>` : "—"}</td></tr>`),
    posts: data.posts.map(item=>`<tr><td><strong>${h(item.title)}</strong><small>${h(item.id)}</small></td><td>${h(item.owner)}</td><td>${badge(item.status)}</td>
       <td>${item.public ? "공개" : "비공개"}</td><td>${item.status === "DELETED" ? "—" : `<div class="actions">${button("내용 보기","admin-post:"+item.id,"outline")}${button(item.status === "VISIBLE" ? "숨김" : "복원","moderate:"+(item.status === "VISIBLE" ? "HIDE" : "RESTORE")+":"+item.id,"outline")}</div>`}</td></tr>`),
    audits: [...data.audits].reverse().map(item=>`<tr><td>${h(({SUSPEND:"이용정지",LIFT:"정지 해제",HIDE:"숨김",RESTORE:"복원"})[item.action] || label(item.action))}</td><td>${h(item.actor)}</td><td>${h(item.target)}</td><td class="pre">${h(item.reason)}</td><td>${stamp(item.created)}</td></tr>`)
  };
  const headers = {projects:["프로젝트","참여자 ID","상태","갱신 시각","신고"],users:["사용자","역할","상태","프로젝트","조치"],
    reports:["접수 번호","신고 내용","상태","접수 시각","조치"],posts:["게시물","작성자 ID","상태","공개 범위","조치"],
    audits:["업무","담당자 ID","대상 ID","사유","처리 시각"]};
  const tab = Object.hasOwn(sections,page) ? page : "projects";
  return `${title("운영 관리","사용자, 프로젝트 운영 현황, 신고와 콘텐츠 조치를 확인하세요.")}
    <nav class="tabs" aria-label="운영 메뉴">${Object.entries(sections).map(([id,text])=>`<a href="#/admin/${id}" class="${id===tab?"active":""}">${text}</a>`).join("")}</nav>
    ${rows[tab].length ? `<div class="panel table-wrap"><table><thead><tr>${headers[tab].map(text=>`<th scope="col">${text}</th>`).join("")}</tr></thead><tbody>${rows[tab].join("")}</tbody></table></div>` : empty("등록된 항목이 없습니다.")}`;
}
