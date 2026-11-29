import {button,empty,h,icon,navButton} from "./ui.js";
import {explore,myProjects,people,peopleResults,profileView,projectCard,projectResults,proposalList,proposalView,shell} from "./views.js";
import {projectView} from "./workspace.js";
import {admin,alerts,community,postView,reports,settings} from "./other.js";
import {auth,formFor} from "./forms.js";

const app = document.querySelector("#app");
const dialog = document.querySelector("#dialog");
const toast = document.querySelector("#toast");
const filters = {query:"",category:"전체",sort:"latest"};
let personQuery = "";
let store, modal, current, toastTimeout, renderId = 0;
let authReturn = "";

async function api(path, payload) {
  const response = await fetch("/api/"+path, payload === undefined ? {} : {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "요청을 처리할 수 없습니다.");
  return data;
}

function flash(text) {
  clearTimeout(toastTimeout);
  toast.textContent = text;
  toast.hidden = false;
  toastTimeout = setTimeout(()=>toast.hidden=true,3800);
}

function getRoute() {
  return (location.hash.replace(/^#\/?/,"") || "explore").split("/").filter(Boolean);
}

async function navigate(route) {
  const next = "#/"+route;
  if (location.hash === next) return render(true);
  location.hash = next;
}

function guarded(titleText) {
  return empty(titleText,"로그인하면 역할에 맞는 기능을 이용할 수 있습니다.",button("로그인","login"));
}

async function render(focus = true) {
  const version = ++renderId;
  const route = getRoute();
  const [page,section,tab] = route;
  let body;
  const context = {route};
  let data;
  try {
    data = await api("bootstrap");
    context.data = data;
    if (page === "explore") body = explore(data,filters);
    else if (page === "people") {
      const profile = data.profiles.find(item=>item.id===section);
      body = section ? profile ? profileView(data,profile) : empty("프로필을 찾을 수 없습니다.","공개 범위를 확인해 주세요.",navButton("프리랜서 목록","people","outline")) : people(data,personQuery);
    } else if (page === "project" && section) {
      const detail = await api("project/"+encodeURIComponent(section));
      context.project = detail.project;
      body = projectView(data,detail,tab);
    } else if (page === "community") {
      const post = data.posts.find(item=>item.id===section);
      context.post = post;
      body = !section || section === "mine" ? community(data,section) : post ? postView(data,post) : empty("게시물을 찾을 수 없습니다.","",navButton("커뮤니티","community","outline"));
    } else if (!data.user) body = guarded("로그인이 필요한 화면입니다.");
    else if (page === "alerts") body = alerts(data);
    else if (page === "settings") body = settings(data);
    else if (page === "admin" && data.user.role === "ADMIN") {
      context.admin = await api("admin");
      body = admin(context.admin,section);
    } else if (data.user.role !== "ADMIN" && page === "mine") body = myProjects(data);
    else if (data.user.role !== "ADMIN" && page === "reports") body = reports(data);
    else if (data.user.role !== "ADMIN" && page === "proposals") {
      if (section && section !== "sent") {
        context.proposal = await api("proposal/"+encodeURIComponent(section));
        body = proposalView(data,context.proposal);
      } else body = proposalList(data,section);
    } else body = empty("이 페이지에 접근할 수 없습니다.","",navButton("프로젝트 탐색","explore","outline"));
  } catch (error) {
    body = empty("화면을 불러올 수 없습니다.",error.message,navButton("프로젝트 탐색","explore","outline"));
  }
  if (version !== renderId) return;
  data ||= {alerts:[],user:null,projects:[],profiles:[]};
  current = context;
  store = data;
  app.innerHTML = shell(data,route,body);
  updateResults();
  if (focus) {
    window.scrollTo(0,0);
    app.querySelector("#content")?.focus({preventScroll:true});
  }
}

function updateResults() {
  const list = document.querySelector("#project-results");
  if (list) {
    const projects = projectResults(store,filters);
    document.querySelector("#result-count").textContent = "프로젝트 "+projects.length+"개";
    list.innerHTML = projects.length ? `<div class="card-grid">${projects.map(item=>projectCard(item)).join("")}</div>` :
      empty("조건에 맞는 프로젝트가 없습니다.","검색어나 분야를 바꾸어 다시 찾아보세요.",button("검색 초기화","reset","outline"));
  }
  const peopleList = document.querySelector("#people-results");
  if (peopleList) peopleList.innerHTML = peopleResults(store,personQuery);
}

function setFilter(value) {
  filters.category = value;
  for (const item of app.querySelectorAll("[data-action^='filter:']")) {
    const selected = item.dataset.action === "filter:"+value;
    item.classList.toggle("selected",selected);
    item.setAttribute("aria-pressed",String(selected));
  }
  updateResults();
}

function openModal(spec) {
  if (!spec) return;
  modal = {...spec,requestId:crypto.randomUUID(),busy:false};
  dialog.innerHTML = `<div class="dialog-head"><h2 id="dialog-title">${h(spec.title)}</h2><button type="button" class="icon-btn" data-action="close" aria-label="닫기">${icon("close")}</button></div>
  ${spec.endpoint ? `<form id="action-form"><div class="dialog-body">${spec.html}</div><div class="form-error" role="alert" hidden></div>
    <div class="dialog-actions">${button("취소","close","outline")}<button class="btn ${spec.danger ? "danger" : "primary"}" type="submit">${h(spec.submit || "저장")}</button></div></form>` :
    `<div class="dialog-body">${spec.html}<div class="form-error" role="alert" hidden></div></div>`}`;
  if (!dialog.open) dialog.showModal();
  (dialog.querySelector("input:not([type=checkbox]),textarea,select") || dialog.querySelector("button"))?.focus();
}

function modalError(error) {
  const target = dialog.querySelector(".form-error");
  if (!target) return;
  target.textContent = error.message;
  target.hidden = false;
}

async function filePayload(file) {
  if (file.size === 0 || file.size > 20*1024*1024) throw new Error("파일은 비어 있지 않은 20 MiB 이하여야 합니다.");
  const data = await new Promise((resolve,reject)=>{
    const reader = new FileReader();
    reader.onload = ()=>resolve(reader.result);
    reader.onerror = ()=>reject(new Error("파일을 읽지 못했습니다."));
    reader.readAsDataURL(file);
  });
  return {name:file.name,content:data.split(",",2)[1]};
}

async function collect(form, spec) {
  const payload = {...spec.values,requestId:spec.requestId};
  for (const element of form.elements) {
    if (!element.name) continue;
    const name = element.name;
    if (name === "categories") continue;
    if (element.type === "checkbox") payload[name] = element.checked;
    else if (element.type === "file") {
      const files = [...element.files];
      if (files.length > 5) throw new Error("최대 5개까지 첨부할 수 있습니다.");
      if (files.reduce((total,file)=>total + file.size,0) > store.uploadLimit) {
        throw new Error("한 번에 첨부하는 파일은 합계 " + (store.uploadLimit / 1048576) + " MiB까지 허용됩니다.");
      }
      payload.files = await Promise.all(files.map(filePayload));
    } else if (element.type === "number") payload[name] = element.value === "" ? null : element.valueAsNumber;
    else if (["skills","specialties"].includes(name)) payload[name] = element.value.split(",").map(item=>item.trim()).filter(Boolean);
    else payload[name] = element.value;
  }
  if (form.querySelector('[name="categories"]')) payload.categories = new FormData(form).getAll("categories");
  return payload;
}

async function loginDemo(role) {
  const spec = modal;
  if (!spec || spec.busy) return;
  spec.busy = true;
  const buttons = dialog.querySelectorAll("button[data-action^='demo-login:']");
  buttons.forEach(item=>item.disabled=true);
  try {
    await api("login",{email:role+"@workblue.local",password:"Workblue123!"});
    dialog.close();
    flash("데모 계정으로 로그인했습니다.");
    await afterLogin(role==="admin" ? "admin" : "explore");
  } catch (error) {
    modalError(error);
  } finally {
    spec.busy = false;
    buttons.forEach(item=>item.disabled=false);
  }
}

async function afterLogin(fallback = getRoute().join("/")) {
  const next = authReturn;
  authReturn = "";
  if (next === "create-project") {
    await render(false);
    if (store.user?.role === "CLIENT") await act("create-project");
    else flash("프로젝트는 의뢰자 계정으로 등록할 수 있습니다.");
  } else await navigate(next || fallback);
}

async function act(action) {
  const [command,arg] = action.split(":");
  if (action === "close") { if (!modal?.busy) dialog.close(); return; }
  if (action === "menu") {
    const expanded = app.querySelector(".layout").classList.toggle("menu-open");
    app.querySelector(".menu-toggle").setAttribute("aria-expanded",String(expanded));
    return;
  }
  if (command === "filter") { setFilter(arg); return; }
  if (action === "reset") {
    filters.query = "";
    document.querySelector("#project-search").value = "";
    setFilter("전체");
    document.querySelector("#project-search").focus();
    return;
  }
  if (["login","signup","recover","demo","guest-project"].includes(action)) {
    if (action === "guest-project") {
      authReturn = "create-project";
      openModal(auth("login",store.demoLogin));
      return;
    }
    if (action === "login" && !authReturn && getRoute()[0] !== "explore") authReturn = getRoute().join("/");
    if (action === "demo" && !store.demoLogin) return;
    openModal(auth(action,store.demoLogin));
    return;
  }
  if (command === "demo-login") {await loginDemo(arg); return;}
  if (action === "logout") {
    await api("logout",{});
    flash("로그아웃했습니다.");
    await navigate("explore");
    return;
  }
  if (action === "read-alerts") {
    await api("read-alerts",{});
    await render(false);
    return;
  }
  if (command === "admin-post") {
    const post = current.admin?.posts.find(item=>item.id===arg);
    if (post) openModal({title:post.title,html:`<p class="pre">${h(post.body)}</p>`});
    return;
  }
  const profile = store.profiles.find(item=>item.id===store.user?.id);
  const userImpact = ["deactivate","delete-account"].includes(action) ? await api("account-impact") : null;
  openModal(formFor(action,{...current,profile,userImpact,portfolio:profile?.portfolios.find(item=>item.id===arg)}));
}

document.addEventListener("click",event=>{
  if (event.target.closest(".skip")) {
    event.preventDefault();
    app.querySelector("#content")?.focus();
    return;
  }
  const control = event.target.closest("[data-action]");
  if (control) {
    void act(control.dataset.action).catch(error=>flash(error.message));
    return;
  }
  if (event.target.closest(".sidebar a") && app.querySelector(".menu-open")) {
    app.querySelector(".layout").classList.remove("menu-open");
    app.querySelector(".menu-toggle").setAttribute("aria-expanded","false");
  }
});
document.addEventListener("input",event=>{
  if (event.target.id === "project-search") {filters.query = event.target.value; updateResults();}
  if (event.target.id === "people-search") {personQuery = event.target.value; updateResults();}
  if (event.target.closest("#action-form") && modal && !modal.busy) modal.requestId = crypto.randomUUID();
});
document.addEventListener("change",event=>{
  if (event.target.id === "project-sort") {filters.sort = event.target.value; updateResults();}
  if (event.target.closest("#action-form") && modal && !modal.busy) modal.requestId = crypto.randomUUID();
});
dialog.addEventListener("cancel",event=>{if (modal?.busy) event.preventDefault();});
dialog.addEventListener("close",()=>{if (!dialog.open) modal=null;});
dialog.addEventListener("submit",async event=>{
  if (event.target.id !== "action-form") return;
  event.preventDefault();
  const spec = modal;
  if (!spec || spec.busy) return;
  spec.busy = true;
  const submit = event.submitter || event.target.querySelector("[type=submit]");
  submit.disabled = true;
  try {
    const result = await api(spec.endpoint,await collect(event.target,spec));
    dialog.close();
    flash(spec.success || "저장했습니다.");
    if (spec.route) await navigate(spec.route(result));
    else if (["login","signup","recover"].includes(spec.endpoint)) await afterLogin();
    else await render(false);
  } catch (error) {
    modalError(error);
  } finally {
    spec.busy = false;
    submit.disabled = false;
  }
});
window.addEventListener("hashchange",()=>render());
window.addEventListener("pageshow",event=>{if (event.persisted) void render(false);});
void render(false);
