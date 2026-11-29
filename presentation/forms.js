import {area,button,check,field,h,input,select,uploads} from "./ui.js";

const dateInput = (name,value) => input(name,value,"",'type="date" required');
const textInput = (name,value,placeholder,max=100) => input(name,value,placeholder,`required maxlength="${max}"`);
const amount = (value) => field("예산 (원)",input("budget",value,"협의 가능",'type="number" min="0" step="1"'));
const url = (value="") => field("HTTPS 링크",input("url",value,"https://…",'type="url" maxlength="2048"'));
const calendar = (item) => `<div class="form-grid">${field("시작일",dateInput("start",item.start))}${field("제출 기한",dateInput("due",item.due))}</div>`;
const confirm = (copy) => check("confirm",copy,false,true);
const password = () => field("비밀번호",input("password","","8자 이상",'type="password" minlength="8" maxlength="64" required'));
const reason = (caption,placeholder) => field(caption,area("reason","",placeholder));
const categories = (values, selected) => `<fieldset><legend>전문 분야</legend><div class="checkbox-grid">${values.map(value =>
  `<label class="check"><input type="checkbox" name="categories" value="${h(value)}" ${selected.includes(value) ? "checked" : ""}>${h(value)}</label>`).join("")}</div></fieldset>`;
const form = (title, endpoint, html, values={}, options={}) => ({title,endpoint,html,values,...options});

export function auth(action, showDemo) {
  if (action === "demo") return {title:"데모 계정으로 로그인",html:`<p>공통 비밀번호 <strong>Workblue123!</strong></p><div class="demo-options">
    ${button("의뢰자 · 이지윤","demo-login:client","outline","projects")}${button("프리랜서 · 김서준","demo-login:freelancer","outline","user")}${button("관리자 · 운영팀","demo-login:admin","outline","shield")}</div>`};
  const signup = action === "signup";
  const recover = action === "recover";
  const heading = signup ? "회원가입" : recover ? "계정 복구" : "로그인";
  return form(heading,action,`${signup ? field("표시 이름",input("name","","2자 이상",'required minlength="2" maxlength="20"'))+
    field("가입 역할",select("role",[["CLIENT","의뢰자"],["FREELANCER","프리랜서"]],"CLIENT")) : ""}
    ${field("이메일",input("email","","name@example.com",'type="email" maxlength="254" required autocomplete="email"'))}
    ${password()}${recover ? confirm("계정을 다시 활성화하는 데 동의합니다.") : ""}
    ${action==="login" ? `<div class="actions">${button("비활성 계정 복구","recover","quiet")}${showDemo ? button("데모 계정","demo","quiet") : ""}</div>` : ""}`,
    {},{submit:heading, success:signup ? "가입되었습니다." : recover ? "계정이 복구되었습니다." : "로그인했습니다."});
}

export function projectForm(data,p={}) {
  return form(p.id ? "공고 편집" : "프로젝트 등록","project",
    `${field("프로젝트 제목",textInput("title",p.title,"예: 브랜드 웹사이트 리뉴얼"))}
     ${categories(data.categories,p.categories || (p.category ? [p.category] : []))}
     ${field("필요 기술",input("skills",(p.skills || []).join(", "),"예: React, Figma",'maxlength="390"'),"쉼표로 구분해 입력하세요.")}
     ${field("작업 내용",area("description",p.description,"어떤 작업이 필요한가요?",4000))}
     ${field("기대 결과",area("outcome",p.outcome,"작업 완료 후 어떤 결과가 필요한가요?"))}
     ${calendar(p)}${amount(p.budget)}`,p.id ? {id:p.id} : {},{route:result=>"project/"+result.id+"/overview"});
}

export function propose(data, p, freelancer) {
  const options = data.mine.filter(item=>item.owner===data.user.id && item.status==="OPEN");
  if (freelancer && !options.length) return {title:"협업 제안",html:`<p>모집 중인 프로젝트를 등록한 뒤 제안할 수 있습니다.</p>${button("프로젝트 등록","create-project")}`};
  const first = freelancer ? field("제안할 프로젝트",select("project",options.map(item=>[item.id,item.title]))) : `<p class="notice">${h(p.title)}</p>`;
  return form(freelancer ? "협업 제안 보내기" : "참여 제안 보내기","proposal",
    first+field("제안 내용",area("content","","함께 하고 싶은 이유와 가능한 작업을 적어 주세요.")),
    freelancer ? {freelancer} : {project:p.id},{submit:"제안 보내기",route:result=>"proposals/"+result.id});
}

export function termForm(p) {
  const pending = p.terms.at(-1)?.status === "PENDING" ? p.terms.at(-1) : null;
  const source = pending || p.terms.find(item=>item.version===p.agreed) || {};
  const change = p.status !== "NEGOTIATING" || !!pending;
  return form(change ? "새 조건 버전 제안" : "첫 협업 조건 작성","terms",
    `${field("작업 범위",area("scope",source.scope || p.description,"작업 범위를 명확하게 적어 주세요.",4000))}
     ${field("기대 결과",area("outcome",source.outcome || p.outcome,"기대하는 결과를 적어 주세요."))}
     ${field("제출 기준",area("criteria",source.criteria,"제출 형식과 검수 기준을 명시해 주세요."))}
     ${calendar({start:source.start || p.start,due:source.due || p.due})}${amount(source.version ? source.budget : p.budget)}
     ${change ? reason("변경 사유","변경하는 항목과 이유를 적어 주세요.") : ""}`,
    {id:p.id,baseVersion:pending?.version ?? p.agreed ?? null});
}

export function profileForm(profile={}) {
  return form("프리랜서 프로필 편집","profile",
    `${field("프로필 직함",input("title",profile.title,"예: 프로덕트 디자이너",'maxlength="60"'))}
     ${field("전문 분야",textInput("specialties",(profile.specialties || []).join(", "),"예: 디자인, 기획",390),"쉼표로 구분해 입력하세요.")}
     ${field("경험 및 소개",area("experience",profile.experience,"관련 경험을 적어 주세요. 경험이 없으면 ‘없음’을 입력하세요."))}
     ${check("public","프로필을 공개합니다.",profile.public)}`,{}, {route:result=>"people/"+result.id});
}

export function portfolioForm(item={}) {
  return form(item.id ? "작업 사례 편집" : "작업 사례 추가","portfolio",
    `${field("작업명",textInput("title",item.title,"작업 사례 이름"))}
     ${field("설명",area("description",item.description,"담당 업무와 결과를 기록해 주세요."))}
     ${url(item.url)}${uploads()}${item.files?.length ? `<p class="muted">기존 파일 ${h(item.files.map(file=>file.name).join(", "))}</p>${check("replaceFiles","이전 첨부 파일을 교체합니다.")}` : ""}
     ${check("public","이 사례를 공개합니다.",item.public)}`,item.id ? {id:item.id} : {});
}

export function postForm(post={}) {
  return form(post.id ? "게시물 편집" : "게시물 작성","post",
    `${field("제목",textInput("title",post.title,"게시물 제목"))}
     ${field("본문",area("body",post.body,"공유할 경험이나 활동을 작성하세요.",4000))}
     ${check("public","이 게시물을 공개합니다.",post.public)}`,post.id ? {id:post.id} : {},
    {route:result=>"community/"+result.id});
}

export function formFor(action, context) {
  const {project:p,proposal,post,data,userImpact,profile,portfolio} = context;
  const [command,arg,second] = action.split(":");
  const id = {id:p?.id};
  const termDecisions = {"term-consent":"CONSENT","term-revoke":"REVOKE","term-withdraw":"WITHDRAW","term-reject":"REJECT","term-end":"END"};
  const terminationDecisions = {"end-accept":"ACCEPT","end-withdraw":"WITHDRAW","end-reject":"REJECT"};
  const proposalDecisions = {"proposal-accept":"ACCEPT","proposal-reject":"REJECT","proposal-withdraw":"WITHDRAW"};
  if (proposalDecisions[action]) return form("제안 응답", "proposal-decision",
    `<p>${h(({ACCEPT:"제안을 수락하고 조건 조율을 시작하시겠어요?",REJECT:"제안을 거절하시겠어요?",WITHDRAW:"보낸 제안을 철회하시겠어요?"})[proposalDecisions[action]])}</p>`,
    {id:proposal.id,decision:proposalDecisions[action]},
    {submit:"확인",route:proposalDecisions[action] === "ACCEPT" ? ()=>"project/"+proposal.project+"/terms" : null});
  if (termDecisions[action]) return form("협업 조건 확인","terms-decision",
    action==="term-end" ? reason("조율 종료 사유","프로젝트가 다시 모집 상태로 전환됩니다.") :
    `<p>조건 v${p.terms.at(-1).version} · ${h(({CONSENT:"최신 조건에 동의",REVOKE:"내 동의 철회",WITHDRAW:"변경안 철회",REJECT:"변경안 거절"})[termDecisions[action]])}</p>`,
    {...id,decision:termDecisions[action],version:p.terms.at(-1)?.version},{submit:"확인"});
  if (terminationDecisions[action]) return form("중도 종료 요청 처리","termination",
    `<p>종료 요청에 대해 선택한 결정을 저장합니다.</p>`,
    {...id,decision:terminationDecisions[action],terminationTime:p.terminations.at(-1)?.id ?? p.terminations.at(-1)?.time},{submit:"확인"});
  const forms = {
    "create-project":()=>projectForm(data),
    "edit-project":()=>projectForm(data,p),
    apply:()=>propose(data,p),
    invite:()=>propose(data,null,arg),
    profile:()=>profileForm(profile),
    portfolio:()=>portfolioForm(portfolio),
    "delete-portfolio":()=>form("작업 사례 삭제","portfolio",confirm("이 작업 사례를 삭제합니다."),{id:arg,delete:true},{submit:"삭제",danger:true}),
    "terms-edit":()=>termForm(p),
    "cancel-project":()=>form("프로젝트 취소","cancel",confirm("관련 제안을 종료하고 프로젝트를 취소합니다."),id,{submit:"프로젝트 취소",danger:true}),
    "progress-add":()=>form("진행 기록 작성","progress",field("기록 유형",select("kind",["진행 공유","질문","답변","참고 정보"].map(x=>[x,x]),"진행 공유"))+
        field("내용",area("body","","상대방에게 공유할 내용을 적어 주세요.")),id),
    "end-request":()=>form("중도 종료 요청","termination",`<p>상대방이 72시간 내에 동의하면 프로젝트가 중도 종료됩니다.</p>${reason("종료 사유","종료하는 이유를 적어 주세요.")}`,
        {...id,decision:"REQUEST"},{submit:"종료 요청"}),
    deliverable:()=>form(p.deliveries.length ? "수정본 재제출" : "결과물 제출","deliverable",
        field("제출 설명",area("description","","작업 결과와 변경 사항을 적어 주세요."))+url()+uploads(),{...id,baseVersion:p.deliveries.length},{submit:"제출"}),
    "request-revision":()=>form("수정 요청","review",field("수정 항목",area("items","","고쳐야 할 내용을 구체적으로 작성해 주세요."))+
        reason("수정 사유","수정을 요청하는 이유를 적어 주세요."),{...id,decision:"REVISE",version:p.deliveries.at(-1).version},{submit:"수정 요청"}),
    approve:()=>form("결과물 승인 및 완료","review",confirm("최신 결과물을 승인하고 프로젝트를 완료합니다."),
        {...id,version:p.deliveries.at(-1).version,decision:"APPROVE"},{submit:"승인 및 완료"}),
    "new-post":()=>postForm(),
    "edit-post":()=>postForm(post),
    "delete-post":()=>form("게시물 삭제","post",confirm("게시물을 목록에서 삭제합니다."),{id:post.id,delete:true},{route:()=>"community",submit:"삭제",danger:true}),
    report:()=>form("신고 접수","report",reason("신고 사유","어떤 문제가 있었는지 적어 주세요.")+url()+uploads(),
        {type:arg,target:second},{submit:"신고 접수",route:()=>"reports"}),
    moderate:()=>form("운영 조치","moderate",reason("처리 사유","사용자에게 안내할 근거를 입력해 주세요."),
        {id:second,decision:arg},{submit:"조치 저장"}),
    deactivate:()=>accountForm(false,userImpact),
    "delete-account":()=>accountForm(true,userImpact)
  };
  return forms[command]?.();
}

function accountForm(remove, impact) {
  const list = (items) => `<ul class="compact">${items.map(item=>`<li>${h(item.title)}</li>`).join("")}</ul>`;
  if (impact.active.length) return {title:"진행 중인 협업이 있습니다",html:"<p>아래 협업을 완료하거나 중도 종료한 뒤 다시 진행해 주세요.</p>"+list(impact.active)};
  return form(remove ? "회원 탈퇴" : "계정 비활성화","account-close",
    `${impact.open.length ? "<p>취소되는 프로젝트</p>"+list(impact.open) : ""}
     ${impact.proposals.length ? "<p>종료되는 제안</p>"+list(impact.proposals) : ""}
     <p>${remove ? "이메일·프로필은 삭제되고, 기존 협업 이력의 작성자는 탈퇴한 사용자로 표시됩니다." : "공개 정보가 숨겨지며 같은 자격 증명으로 계정을 복구할 수 있습니다."}</p>
     ${password()}${confirm("위 내용을 확인하고 진행합니다.")}`,
    {decision:remove ? "DELETE" : "DEACTIVATE"},{submit:remove ? "회원 탈퇴" : "비활성화",danger:true,route:()=>"explore"});
}
