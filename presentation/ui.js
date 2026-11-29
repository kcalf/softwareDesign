export const icons = {
  projects: '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12a14 14 0 0 0 18 0m-9 1v3"/>',
  people: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-3.9M15 3.2a4 4 0 0 1 0 7.6"/><circle cx="9" cy="7" r="4"/>',
  chat: '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8A8.5 8.5 0 0 1 12.5 20a8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7A8.5 8.5 0 0 1 4 11.5a8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/><path d="M8 12h8"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  inbox: '<path d="M4 4h16l2 10v5a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1v-5Zm-2 10h6l2 2h4l2-2h6"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12a2 2 0 0 0 4 0"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="m9 3-.6 2.4-2 .9L4 5.6 2.4 8.4 4 10.2v3.6l-1.6 1.8L4 18.4l2.4-.7 2 .9L9 21h6l.6-2.4 2-.9 2.4.7 1.6-2.8-1.6-1.8v-3.6l1.6-1.8L20 5.6l-2.4.7-2-.9L15 3Z"/>',
  shield: '<path d="M12 22S4 18 4 11V5l8-3 8 3v6c0 7-8 11-8 11Z"/><path d="m9 12 2 2 4-4"/>',
  search: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>',
  won: '<path d="m4 6 4 12 4-12 4 12 4-12M3 11h18m-17 3h16"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  code: '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-2-15-4 18"/>',
  design: '<path d="m12 3 9 9-9 9-9-9 9-9Zm0 5v8m-4-4h8"/>',
  write: '<path d="m4 16 12-12a2 2 0 0 1 3 3L7 19l-4 1 1-4Zm10-10 4 4"/>',
  data: '<path d="M4 20h16M7 16v-4m5 4V6m5 10V9"/>',
  translate: '<path d="M3 5h12M9 3v2M5 8c1 4 5 7 9 8M13 5c-1 6-6 10-10 12m10 4 4-10 4 10m-7-3h6"/>',
  file: '<path d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2Z"/><path d="M14 2v6h5M8 13h7m-7 4h7"/>',
  link: '<path d="M10 13a4 4 0 0 0 6 .4l4-4a4 4 0 0 0-6-6l-2 2m2 6a4 4 0 0 0-6-.4l-4 4a4 4 0 0 0 6 6l2-2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 22v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  flag: '<path d="M4 22V3m0 1c7-5 9 5 16 0v12c-7 5-9-5-16 0"/>'
};

const labels = {
  OPEN: "모집 중", NEGOTIATING: "조율 중", IN_PROGRESS: "진행 중", REVIEW: "검토 중",
  REVISION: "수정 중", COMPLETED: "완료", CANCELLED: "취소", TERMINATED: "중도 종료",
  ON_HOLD: "보류", PENDING: "응답 대기", CONFIRMED: "확정", REJECTED: "거절",
  WITHDRAWN: "철회", EXPIRED: "만료", CLOSED: "종료", SUPERSEDED: "이전 버전",
  ACTIVE: "활성", INACTIVE: "비활성", SUSPENDED: "이용정지", DELETED: "삭제",
  VISIBLE: "게시 중", HIDDEN: "운영 숨김", RECEIVED: "접수", INVESTIGATING: "검토 중",
  RESOLVED: "처리 완료", DISMISSED: "반려", SUBMITTED: "제출됨", REVISION_REQUESTED: "수정 요청",
  APPROVED: "승인", ACCEPTED: "동의", CONSENT: "동의", REVOKE: "동의 철회", REJECT: "거절", WITHDRAW: "철회",
  CLIENT: "의뢰자", FREELANCER: "프리랜서", ADMIN: "관리자"
};
const categoryIcons = {"개발":"code","디자인":"design","기획":"grid","콘텐츠":"write","번역":"translate","데이터":"data"};
const colors = {"개발":"blue","디자인":"violet","기획":"amber","콘텐츠":"mint","번역":"rose","데이터":"sky"};
const statusColor = {OPEN:"mint", NEGOTIATING:"amber", IN_PROGRESS:"blue", REVIEW:"violet", REVISION:"amber",
  COMPLETED:"mint", CONFIRMED:"mint", ACTIVE:"mint", SUSPENDED:"rose", ON_HOLD:"amber", APPROVED:"mint", RECEIVED:"blue"};

export const h = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
export const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.file}</svg>`;
export const label = (value) => labels[value] || value || "—";
export const badge = (value) => `<span class="badge ${statusColor[value] || "neutral"}">${h(label(value))}</span>`;
export const category = (value) => `<span class="category-icon ${colors[value] || "blue"}">${icon(categoryIcons[value])}</span>`;
export const avatar = (value) => `<span class="avatar" aria-hidden="true">${h((value || "?")[0])}</span>`;
export const button = (text, action, css = "primary", symbol = "") => `<button type="button" class="btn ${css}" data-action="${h(action)}">${symbol ? icon(symbol) : ""}${h(text)}</button>`;
export const navButton = (text, route, css = "primary", symbol = "") => `<a class="btn ${css}" href="#/${h(route)}">${symbol ? icon(symbol) : ""}${h(text)}</a>`;
export const title = (heading, description = "", actions = "") => `<header class="page-title"><div><h1>${h(heading)}</h1>${description ? `<p>${h(description)}</p>` : ""}</div>${actions}</header>`;
export const panel = (heading, body, aside = "") => `<section class="panel"><header class="panel-head"><h2>${h(heading)}</h2>${aside}</header>${body}</section>`;
export const empty = (heading, message = "", action = "") => `<div class="empty">${icon("inbox")}<strong>${h(heading)}</strong>${message ? `<p>${h(message)}</p>` : ""}${action}</div>`;
export const dateShort = (value) => value ? typeof value === "string" ? h(value.slice(5).replace("-", ".")) : new Intl.DateTimeFormat("ko-KR",{month:"short",day:"numeric",timeZone:"Asia/Seoul"}).format(value*1000) : "—";
export const stamp = (value) => value ? new Intl.DateTimeFormat("ko-KR",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Seoul"}).format(value*1000) : "—";
export const won = (value) => value == null ? "협의" : `${Number(value).toLocaleString("ko-KR")}원`;
export const tags = (values = []) => `<div class="tags">${values.map((value) => `<span>${h(value)}</span>`).join("")}</div>`;
export const link = (value) => value && value.startsWith("https://") ? `<a class="file-link" href="${h(value)}" target="_blank" rel="noopener noreferrer">${icon("link")}참고 링크 열기</a>` : "";
export const fileLinks = (item) => `<div class="file-list">${link(item.url)}${(item.files || []).map((file) => `<a class="file-link" href="/api/file/${h(file.id)}">${icon("file")}${h(file.name)} <small>${Math.ceil(file.size/1024)} KB</small></a>`).join("")}</div>`;
export const field = (label, controls, note = "") => `<label class="field"><span>${h(label)}</span>${controls}${note ? `<small>${h(note)}</small>` : ""}</label>`;
export const input = (name, value = "", placeholder = "", extras = 'required') => `<input name="${h(name)}" value="${h(value)}" placeholder="${h(placeholder)}" ${extras}>`;
export const area = (name, value = "", placeholder = "", max = 2000, required = true) => `<textarea name="${h(name)}" rows="4" placeholder="${h(placeholder)}" maxlength="${max}" ${required ? "required" : ""}>${h(value)}</textarea>`;
export const select = (name, options, value = "", placeholder = "선택해 주세요") => `<select name="${h(name)}" required><option value="">${h(placeholder)}</option>${options.map(([id,title]) => `<option value="${h(id)}" ${id === value ? "selected" : ""}>${h(title)}</option>`).join("")}</select>`;
export const check = (name, text, checked = false, required = false) => `<label class="check"><input type="checkbox" name="${h(name)}" ${checked ? "checked" : ""} ${required ? "required" : ""}>${h(text)}</label>`;
export const uploads = () => field("파일 첨부", '<input name="upload" type="file" multiple accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.zip">', "최대 5개 · 파일당 20 MiB · PDF, DOCX, TXT, PNG, JPG, ZIP");
