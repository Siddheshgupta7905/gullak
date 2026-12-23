const root = document.querySelector("#root");
const modal = document.querySelector("#modal");
const modalContent = document.querySelector("#modal-content");
const toastEl = document.querySelector("#toast");
let session = null, data = null, authMode = "login", planResult = null, chartObserver = null, toastTimer;
let bureauFilter = "CIBIL";
const money = n => new Intl.NumberFormat("en-IN", {style:"currency",currency:"INR",minimumFractionDigits:n%100?2:0,maximumFractionDigits:2}).format(n/100);
const amountInput = n => (n/100).toFixed(2);
const dateText = d => d ? new Intl.DateTimeFormat("en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"}).format(new Date(d+"T00:00:00Z")) : "";
const esc = x => String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const today = () => data?.today || new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const pct = n => n===null ? "Not applicable" : n.toLocaleString("en-IN",{maximumFractionDigits:2})+"%";
const latest = () => data.scores.at(-1);
const randomKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
const kinds = {card:"Credit card",loan:"Loan"};
const tabs = {overview:["Overview","▦"],accounts:["Credit accounts","▤"],plan:["Repayment plan","≡"],progress:["Credit history","↗"],settings:["Settings","⚙"]};
const page = () => Object.hasOwn(tabs,location.hash.slice(1)) ? location.hash.slice(1) : "overview";
const mark = '<span class="brandmark" aria-hidden="true"></span>';
const wordmark = () => mark+'<span>gullak<span class="dot">.</span></span>';
const button = (label,action,cls="",id="") => `<button type="button" class="${cls}" data-action="${action}"${id!==""?` data-id="${id}"`:""}>${label}</button>`;
const sectionHead=(title,desc="",action="")=>`<div class="section-head"><div><h2>${title}</h2>${desc?`<p>${desc}</p>`:""}</div>${action}</div>`;
const heading=(title,desc,actions="")=>`<div class="pagehead"><div><h1>${title}</h1><p>${desc}</p></div><div class="actions">${actions}</div></div>`;
const empty=(title,desc,action="")=>`<div class="empty"><h3>${title}</h3><span>${desc}</span>${action}</div>`;
const metric=(label,value,desc="",cls="")=>`<div><span class="metric-label">${label}</span><strong class="metric-value money ${cls}">${value}</strong>${desc?`<span class="metric-hint">${desc}</span>`:""}</div>`;
const meter=(value,label)=>`<meter min="0" max="100" value="${Math.min(100,Math.max(0,value))}" aria-label="${esc(label)}"></meter>`;
const field=(label,name,attrs="",value="",hint="",full=false)=>`<div class="field${full?" full":""}"><label for="${name}">${label}</label><input id="${name}" name="${name}" ${attrs} value="${esc(value)}">${hint?`<small>${hint}</small>`:""}</div>`;
const selectField=(label,name,options,value,full=false)=>`<div class="field${full?" full":""}"><label for="${name}">${label}</label><select id="${name}" name="${name}">${options.map(([v,l])=>`<option value="${esc(v)}"${v===value?" selected":""}>${esc(l)}</option>`).join("")}</select></div>`;
const errorBox=()=>'<div class="form-error" role="alert"></div>';
const formFooter=(label)=>`<div class="form-footer">${button("Cancel","close","secondary")}<button type="submit">${label}</button></div>`;
const resources=`<div class="source-list"><div><a href="https://www.cibil.com/faq-brochure" target="_blank" rel="noopener noreferrer">TransUnion CIBIL · Credit report and score guidance</a><p>Understand score factors, report errors and sensible repayment habits.</p></div><div><a href="https://www.cibil.com/freecibilscore" target="_blank" rel="noopener noreferrer">TransUnion CIBIL · Request your free score and report</a><p>Obtain your own bureau-reported information.</p></div><div><a href="https://rbi.org.in/CommonPerson/images/FAME202426022024.pdf#page=11" target="_blank" rel="noopener noreferrer">Reserve Bank of India · Financial awareness material</a><p>Credit report access and correction of inaccurate information.</p></div></div>`;

async function api(path,{method="GET",body}={}){
  let response;
  try {
    response=await fetch("/api"+path,{method,credentials:"same-origin",
      headers:{...(body!==undefined?{"Content-Type":"application/json"}:{}),...(session?{"X-CSRF-Token":session.csrf}:{})},
      ...(body!==undefined?{body:JSON.stringify(body)}:{})});
  } catch {throw new Error("Unable to connect. Check your connection and try again.");}
  let json;
  try {json=await response.json();} catch {throw new Error("The server returned an unexpected response.");}
  if(!response.ok){
    if(response.status===401 && session && !path.includes("/auth/")){
      session=null;data=null;modal.close();showAuth();notify("Your session expired. Sign in again.");
    }
    throw new Error(typeof json.detail==="string"?json.detail:"Request failed. Please try again.");
  }
  return json;
}
function notify(message){clearTimeout(toastTimer);toastEl.textContent=message;toastEl.classList.add("visible");toastTimer=setTimeout(()=>toastEl.classList.remove("visible"),4500);}
function showError(form,error){const box=form.querySelector(".form-error");if(box)box.textContent=error.message||String(error);}
async function busy(form,work){
  const controls=[...form.querySelectorAll("button[type=submit], input, select")].filter(c=>!c.disabled);
  controls.forEach(b=>b.disabled=true);form.setAttribute("aria-busy","true");
  const box=form.querySelector(".form-error");if(box)box.textContent="";
  try{await work();}catch(error){showError(form,error);}finally{controls.forEach(b=>b.disabled=false);form.removeAttribute("aria-busy");}
}
function paise(value){
  if(!/^\d{1,10}(?:\.\d{1,2})?$/.test(String(value)))throw new Error("Enter a non-negative amount in rupees with up to two decimal places.");
  const [r,p=""]=String(value).split(".");
  const result=Number(r)*100+Number(p.padEnd(2,"0"));
  if(!Number.isSafeInteger(result)||result>100000000000)throw new Error("Amount exceeds the supported limit.");
  return result;
}
function showAuth(){
  chartObserver?.disconnect();
  const register=authMode==="register";
  root.innerHTML=`<main class="auth"><section class="auth-story"><a class="wordmark" href="/">${wordmark()}</a>
  <div class="auth-message"><h1>Small steps.<br>Stronger credit.</h1><p>Build a clearer picture of your credit, plan affordable repayments and see your progress over time.</p><div class="auth-list"><div>Understand your credit utilisation</div><div>Plan repayments around your budget</div><div>Track scores from your credit reports</div></div></div><div class="auth-footer">Gullak · Personal credit health, in Indian rupees</div></section>
  <section class="auth-panel"><div class="auth-content"><p class="eyebrow">Your financial workspace</p><h2>${register?"Create your account":"Welcome to Gullak"}</h2><p class="muted">${register?"Keep your credit information private in your personal workspace.":"Sign in to manage your credit accounts."}</p>
  <form data-form="${register?"register":"login"}" class="form-stack">
  ${field("Username","username",'autocomplete="username" required minlength="3" maxlength="32" pattern="[a-zA-Z0-9_.\\-]+"',"",register?"3–32 letters, numbers, dots, underscores or hyphens.":"")}
  ${field("Password","password",`type="password" autocomplete="${register?"new-password":"current-password"}" required minlength="12" maxlength="128"`,"",register?"Use at least 12 characters. Keep your password somewhere safe.":"")}
  ${errorBox()}<button class="auth-submit" type="submit">${register?"Create account":"Sign in"}</button></form>
  <div class="switch smallprint">${register?"Already have an account?":"New to Gullak?"}${button(register?"Sign in":"Create an account","toggle-auth","text")}</div></div></section></main>`;
}
async function load(){data=await api("/dashboard");if(!data.scores.some(s=>s.bureau===bureauFilter)&&data.scores.length)bureauFilter=latest().bureau;render();}
function shell(inner){
  const p=page();
  root.innerHTML=`<div class="shell"><aside class="sidebar"><a href="#overview" class="wordmark">${wordmark()}</a><div class="side-caption">My workspace</div>
  <nav class="nav" aria-label="Main navigation">${Object.entries(tabs).map(([key,[label,icon]])=>`<a href="#${key}" ${p===key?'aria-current="page"':""}><span class="nav-icon" aria-hidden="true">${icon}</span>${label}</a>`).join("")}</nav>
  <div class="sidebar-bottom"><span class="user-label">${esc(session.username)}</span><span>Personal workspace</span>${button("Sign out","logout","secondary")}</div></aside>
  <main class="main"><header class="topline"><span>${tabs[p][0]}</span><span>${dateText(data.today)}</span><div class="mobile-brand">${button("Sign out","logout","text small")}</div></header><div class="content">${inner}<footer class="pagefoot"><span>Gullak · INR</span><a href="#settings">Data & privacy</a><a href="#progress">Credit report resources</a></footer></div></main></div>`;
}
function render(){
  chartObserver?.disconnect();
  if(!session||!data){showAuth();return;}
  switch(page()){
    case "accounts":shell(accountsPage());break;
    case "plan":shell(planPage());if(planResult||data.saved_plan)drawPlan(planResult||data.saved_plan);break;
    case "progress":shell(progressPage());drawHistory();break;
    case "settings":shell(settingsPage());break;
    default:shell(overviewPage());break;
  }
}
function dueStatus(a){return a.due===0?["No dues","neutral"]:a.due_date<data.today?["Overdue","urgent"]:a.due_date===data.today?["Due today","urgent"]:["Due "+dateText(a.due_date),"next"];}
function overviewPage(){
  const s=data.stats,score=latest();
  const scoreContent=score?`<div><span class="score-number">${score.score}</span><span class="score-range">/ 900</span>${meter((score.score-300)/600*100,"Reported score position within 300–900")}<p class="smallprint">${esc(score.bureau)} · ${dateText(score.observed_on)}</p></div>`:`<div><h2>Know where you stand.</h2><p class="muted">Add a score from your credit report to begin tracking.</p></div>`;
  const accountMetrics=data.accounts.length?`<div class="metric-row">${metric("Outstanding balances",money(s.total_balance),data.accounts.length+" tracked accounts")}${metric("Revolving credit use",s.utilization===null?"No cards":pct(s.utilization),s.credit_limit?`${money(s.card_balance)} of ${money(s.credit_limit)}`:"Add a credit card",s.utilization>100?"alert":"")}</div><div class="metric-row">${metric("Due in 30 days",money(s.due_30),"Includes overdue obligations")}${metric("Overdue",money(s.overdue),s.overdue_count===1?"1 overdue account":s.overdue_count+" overdue accounts",s.overdue?"alert":"")}</div>`:empty("Start with your actual balances","Add a card or loan using the amounts and repayment dates shown on your latest statement.",button("Add credit account","new-account"));
  return heading("Your credit health","A practical view of your balances, repayments and credit history.",button("Add account","new-account","secondary")+button("Plan repayments","go-plan"))+`
  <div class="overview-grid"><section class="panel score-panel"><p class="eyebrow">Reported credit score</p>${scoreContent}<div class="score-foot"><span class="smallprint">${score?"Reported score, not a prediction.":""}</span>${button(score?"Update score":"Add score","new-score","secondary small")}</div></section><section class="panel metric-panel">${accountMetrics}</section></div>
  <div class="split"><section class="panel">${sectionHead("Your next steps","Based on the information you entered.")}<div class="action-list">${data.actions.map(a=>`<div class="action-line"><span class="action-indicator ${a.priority}"></span><div><h3>${esc(a.title)}</h3><p>${esc(a.detail)}</p>${a.amount!==undefined?`<div class="amount-note money">${money(a.amount)}</div>`:""}</div><a href="#${a.link}">Review →</a></div>`).join("")}</div></section>
  <section class="panel">${sectionHead("Upcoming repayments","Overdue and next 30 days.",'<a href="#accounts">All accounts</a>')}${s.due_accounts.length?s.due_accounts.slice(0,6).map(a=>{const [label,color]=dueStatus(a);return `<div class="list-row"><div><strong>${esc(a.name)}</strong><div class="status ${color}">${label}</div></div><div class="right"><strong class="money">${money(a.due)}</strong><div class="smallprint">${kinds[a.kind]}</div></div></div>`}).join(""):empty("No repayments scheduled",data.accounts.length?"Update your accounts as new statements arrive.":"Account due dates will appear here once added.")}</section></div>`;
}
function accountsPage(){
  const list=data.accounts;
  const accountsTable=list.length?`<div class="table-scroll"><table class="data-table"><thead><tr><th>Account</th><th>Outstanding</th><th>Credit use</th><th>Remaining due</th><th>Actions</th></tr></thead><tbody>${list.map(a=>{
    const [status,color]=dueStatus(a),u=a.kind==="card"?a.balance/a.credit_limit*100:null;
    return `<tr><td><strong>${esc(a.name)}</strong><span class="minor">${kinds[a.kind]} · as of ${dateText(a.as_of)}</span></td><td class="money">${money(a.balance)}</td><td class="table-meter">${u!==null?pct(u)+meter(u,"Credit utilisation for "+a.name):"Loan"}</td><td><strong class="money">${money(a.due)}</strong><span class="status ${color}">${status}</span></td><td><div class="row-actions">${button("Record payment","payment","small",a.id)}${button("Edit","edit-account","secondary small",a.id)}${a.due?button("Calendar","calendar","secondary small",a.id):""}</div></td></tr>`}).join("")}</tbody></table></div>`:empty("No accounts yet","Add your credit cards and loans to see your total dues and revolving credit use.",button("Add an account","new-account"));
  return heading("Credit accounts","Keep balances and upcoming dues current using your lender statements.",button("Add account","new-account"))+
    `<div class="stack"><section class="panel">${sectionHead("Your accounts",list.length?list.length+" account"+(list.length===1?"":"s"):"")} ${accountsTable}</section>
    <section class="panel">${sectionHead("Recorded repayments",data.payment_count?"Showing latest "+data.payments.length+" of "+data.payment_count+" repayments.":"")}${data.payments.length?`<div class="table-scroll"><table class="data-table compact"><thead><tr><th>Account</th><th>Date paid</th><th class="right">Amount</th><th></th></tr></thead><tbody>${data.payments.map(p=>`<tr><td>${esc(p.account_name)}${p.account_id===null?' <span class="minor">Removed account</span>':""}</td><td class="nowrap">${dateText(p.paid_on)}</td><td class="right money">${money(p.amount)}</td><td class="right">${button("Remove","delete-payment","danger small",p.id)}</td></tr>`).join("")}</tbody></table></div>`:empty("No repayments recorded","Record a completed repayment from an account to build your history.")}</section></div>`;
}
function planPage(){
  const prefs=planResult??data.preferences;
  return heading("Repayment plan","Decide how to use your available repayment budget, with required dues first.")+
    `<div class="calc-layout"><section class="panel">${sectionHead("Set your budget")}<form data-form="plan" class="form-stack">
    ${field("Funds available for credit repayments (₹)","budget",'inputmode="decimal" required',prefs.budget===null?"":amountInput(prefs.budget),"Use money available after essential living costs and emergency needs.")}
    ${field("Card utilisation planning target (%)","target",'type="number" min="1" max="100" step="1" required',prefs.target,"An editable planning preference, not a bureau scoring threshold.")}
    ${errorBox()}<button type="submit" name="intent" value="preview">Calculate plan</button><button type="submit" name="intent" value="save" class="secondary">Save budget preferences</button></form>
    <div class="callout">Funds go to overdue and upcoming dues first, ordered by date. Remaining funds lower the highest-utilisation cards towards the selected target.</div></section>
    <section class="panel" id="plan-output">${sectionHead("Your repayment allocation")}${empty("Calculate your plan","Enter funds available for repayment to compare allocations and possible credit utilisation outcomes.")}</section></div>`;
}
function drawPlan(result){
  const target=document.querySelector("#plan-output");if(!target)return;
  target.innerHTML=sectionHead("Your repayment allocation","Based on balances and due dates currently recorded.")+
  `<div class="plan-totals"><div><span class="metric-label">Required dues funded</span><strong class="money">${money(result.required_allocated)}</strong></div><div><span class="metric-label">Extra card repayment</span><strong class="money">${money(result.extra_allocated)}</strong></div><div><span class="metric-label">Unallocated funds</span><strong class="money">${money(result.unallocated)}</strong></div></div>
  ${result.shortfall?`<div class="callout attention"><strong>${money(result.shortfall)} in required dues remains unfunded.</strong> Avoid extra repayments until required obligations are covered. If you cannot pay, contact your lender promptly.</div>`:""}
  ${result.before!==null?`<div class="plan-chart"><div>${metric("Current utilisation",pct(result.before))}${meter(result.before,"Current card utilisation")}</div><div>${metric("Projected utilisation",pct(result.after))}${meter(result.after,"Projected card utilisation")}</div></div>`:""}
  ${result.allocations.length?`<div class="table-scroll"><table class="data-table plan-table"><thead><tr><th>Account</th><th>Due funded</th><th>Unfunded dues</th><th>Extra</th><th>Total allocation</th><th>Card use after</th></tr></thead><tbody>${result.allocations.map(a=>`<tr><td><strong>${esc(a.name)}</strong><span class="minor">${kinds[a.kind]}</span></td><td class="money">${money(a.required)}</td><td class="money">${money(a.unfunded)}</td><td class="money">${money(a.extra)}</td><td class="money"><strong>${money(a.total)}</strong></td><td>${a.kind==="card"?pct(a.after_utilization):"Loan"}</td></tr>`).join("")}</tbody></table></div>`:empty("No accounts to allocate","Add credit accounts to calculate a personalised repayment plan.",button("Add account","new-account"))}
  <p class="section-note">Projection assumes card repayments reduce the recorded balance with no new spending, fees or limit changes. Loan principal is not projected. This plan does not make payments or predict bureau scores.</p>`;
}
function progressPage(){
  const scores=data.scores.filter(s=>s.bureau===bureauFilter);
  let current=scores.at(-1),previous=scores.at(-2);
  const change=current&&previous?current.score-previous.score:null;
  const chart=current?`<div class="plan-chart">${metric("Latest reported score",current.score,dateText(current.observed_on))}${metric("Change since previous report",change===null?"First record":(change>0?"+":"")+change,previous?dateText(previous.observed_on):"Add another report to compare")}</div><div class="chart-wrap"><canvas id="score-chart" aria-label="Credit score history chart with dates and reported values" role="img"></canvas></div>`:"";
  const table=scores.length?`<div class="table-scroll"><table class="data-table compact"><thead><tr><th>Report date</th><th>Reported score</th><th></th></tr></thead><tbody>${[...scores].reverse().map(s=>`<tr><td>${dateText(s.observed_on)}</td><td><strong>${s.score}</strong></td><td class="right">${button("Remove","delete-score","danger small",s.id)}</td></tr>`).join("")}</tbody></table></div>`:empty("No score recorded for this bureau","Enter a report date and the score shown on that report.",button("Add reported score","new-score"));
  return heading("Credit history","Compare scores from the same bureau over time. Gullak only displays scores you enter.",button("Add reported score","new-score"))+
    `<div class="progress-layout"><section class="panel">${sectionHead("Reported scores","Filter by credit bureau.")}${selectField("Credit bureau","bureau-filter",["CIBIL","Experian","Equifax","CRIF High Mark"].map(x=>[x,x]),bureauFilter)}${chart}${table}</section><section class="panel">${sectionHead("Review your credit report")}<p class="muted">Check account ownership, repayment records and unfamiliar enquiries. Raise inaccuracies with the relevant lender or bureau.</p><form class="form-stack" data-form="review">${field("Last review date","review_date",`type="date" max="${today()}"`,data.preferences.review_date??"")}${errorBox()}<button type="submit" class="secondary">Save review date</button></form><div class="source-list"><div><p class="smallprint">Indian credit bureaus provide a free full credit report once per calendar year to consumers with available credit history.</p></div></div>${resources}</section></div>`;
}
function drawHistory(){
  const canvas=document.querySelector("#score-chart");if(!canvas)return;
  const scores=data.scores.filter(s=>s.bureau===bureauFilter);if(!scores.length)return;
  const draw=()=>{
    const rect=canvas.getBoundingClientRect(),dpr=Math.max(1,window.devicePixelRatio||1);
    const w=Math.max(200,rect.width),h=Math.max(200,rect.height);
    canvas.width=w*dpr;canvas.height=h*dpr;const ctx=canvas.getContext("2d");ctx.scale(dpr,dpr);
    const pad={left:42,right:18,top:21,bottom:35};const innerW=w-pad.left-pad.right,innerH=h-pad.top-pad.bottom;
    const ts=scores.map(s=>Date.parse(s.observed_on+"T00:00:00Z")),min=ts[0],max=ts.at(-1);
    const x=i=>pad.left+(min===max?innerW/2:(ts[i]-min)/(max-min)*innerW);
    const y=score=>pad.top+(900-score)/600*innerH;
    ctx.font="11px system-ui";ctx.fillStyle="#65736a";ctx.textAlign="right";ctx.strokeStyle="#e0e5dc";ctx.lineWidth=1;
    for(const val of [300,450,600,750,900]){ctx.beginPath();ctx.moveTo(pad.left,y(val));ctx.lineTo(w-pad.right,y(val));ctx.stroke();ctx.fillText(String(val),pad.left-7,y(val)+4);}
    ctx.strokeStyle="#24624f";ctx.lineWidth=2.5;ctx.beginPath();scores.forEach((s,i)=>i?ctx.lineTo(x(i),y(s.score)):ctx.moveTo(x(i),y(s.score)));ctx.stroke();
    ctx.fillStyle="#24624f";for(let i=0;i<scores.length;i++){ctx.beginPath();ctx.arc(x(i),y(scores[i].score),4,0,Math.PI*2);ctx.fill();}
    ctx.fillStyle="#65736a";ctx.textAlign="left";ctx.fillText(dateText(scores[0].observed_on),pad.left,h-9);if(scores.length>1){ctx.textAlign="right";ctx.fillText(dateText(scores.at(-1).observed_on),w-pad.right,h-9);}
  };
  chartObserver=new ResizeObserver(draw);chartObserver.observe(canvas);draw();
}
function settingsPage(){return heading("Settings","Manage your personal information and account.")+
  `<div class="settings-grid"><section class="panel">${sectionHead("Your account")}<p>Signed in as <strong>${esc(session.username)}</strong>.</p><div class="actions">${button("Change password","change-password","secondary")}${button("Sign out","logout","secondary")}</div></section>
  <section class="panel">${sectionHead("Export your data")}<p>Download your own credit accounts, reported scores, repayment history and planning preferences as a JSON file.</p><a class="download-link" href="/api/export" download>Download data (JSON)</a></section>
  <section class="panel">${sectionHead("Privacy")}<p>Gullak stores the information you enter in your private workspace. Do not enter PAN, card numbers, bank credentials or OTPs. Account labels are sufficient.</p><p>There is no connection to your bank or credit bureau. Only you can update your records.</p></section>
  <section class="panel danger-zone">${sectionHead("Delete your workspace")}<p>Remove your account, credit data, scores, repayment history and active sessions permanently.</p>${button("Delete account","delete-profile","danger")}</section></div>`;}
function openDialog(title,subtitle,body){
  modalContent.innerHTML=`<div class="dialog-body"><div class="dialog-head"><div><h2 id="dialog-title">${title}</h2>${subtitle?`<p class="smallprint">${subtitle}</p>`:""}</div><button type="button" data-action="close" class="close" aria-label="Close dialog">×</button></div>${body}</div>`;
  if(!modal.open)modal.showModal();
}
function accountDialog(id){
  const a=data.accounts.find(x=>x.id===id);const edit=!!a;
  openDialog(edit?"Edit credit account":"Add credit account","Use values from your lender's latest statement.",`<form data-form="account" data-id="${a?.id??""}" data-version="${a?.version??""}">
  <div class="form-grid">${field("Account label","name",'required maxlength="70"',a?.name??"","Use a recognisable label, not an account number.",true)}
  ${selectField("Account type","kind",[["card","Credit card"],["loan","Loan"]],a?.kind??"card")}
  ${field("Outstanding balance (₹)","balance",'inputmode="decimal" required',edit?amountInput(a.balance):"")}
  <div id="credit-limit-field">${field("Credit limit (₹)","credit_limit",'inputmode="decimal" required',a?.credit_limit?amountInput(a.credit_limit):"")}</div>
  ${field("Remaining amount due (₹)","due",'inputmode="decimal" required',edit?amountInput(a.due):"","Enter 0 if nothing is currently due.")}
  ${field("Due date","due_date",'type="date"',a?.due_date??"","Required when the remaining due is greater than zero.")}
  ${field("Balance as of","as_of",`type="date" max="${today()}" required`,a?.as_of??today())}</div>
  ${errorBox()}${edit?'<div class="form-footer">'+button("Remove account","delete-credit","danger small",a.id)+'</div>':""}${formFooter(edit?"Save changes":"Add account")}</form>`);
  toggleLimit();
}
function toggleLimit(){
  const kind=modal.querySelector("#kind"),limit=modal.querySelector("#credit_limit-field");
  if(!kind||!limit)return;limit.classList.toggle("hidden",kind.value==="loan");limit.querySelector("input").required=kind.value==="card";
}
function paymentDialog(id){
  const a=data.accounts.find(x=>x.id===id);if(!a)return;
  openDialog("Record repayment",`<span>${esc(a.name)} · Current outstanding ${money(a.balance)}</span>`,`<form data-form="payment" data-id="${id}" data-version="${a.version}">
    <div class="form-grid">${field("Amount paid (₹)","amount",'inputmode="decimal" required',"")}${field("Date paid","paid_on",`type="date" max="${today()}" required`,today())}
    ${field("Updated outstanding balance (₹)","balance",'inputmode="decimal" required',"","Enter the lender's updated amount, not an estimate.")}
    ${field("Updated remaining due (₹)","due",'inputmode="decimal" required',"","Enter 0 if the due amount is fully cleared.")}
    ${field("Next or remaining due date","due_date",'type="date"',a.due_date??"")}
    ${field("Updated balance as of","as_of",`type="date" max="${today()}" required`,today())}</div>
    <p class="section-note">This records a payment you already made. Gullak does not initiate bank transactions or infer loan principal from instalments.</p>
    ${errorBox()}${formFooter("Record payment")}</form>`);
}
function scoreDialog(){openDialog("Add reported score","Enter the values exactly as shown in your credit report.",`<form data-form="score"><div class="form-grid">
  ${selectField("Credit bureau","bureau",["CIBIL","Experian","Equifax","CRIF High Mark"].map(x=>[x,x]),bureauFilter,true)}
  ${field("Reported score","score",'type="number" min="300" max="900" step="1" required',"")}
  ${field("Report date","observed_on",`type="date" max="${today()}" required`,today())}</div>${errorBox()}${formFooter("Save score")}</form>`);}
function confirmation(title,desc,form,id){openDialog(title,desc,`<form data-form="${form}" data-id="${id}">${errorBox()}<div class="form-footer">${button("Cancel","close","secondary")}<button class="danger" type="submit">Remove</button></div></form>`);}
function calendar(id){
  const a=data.accounts.find(x=>x.id===id);if(!a?.due_date)return;
  const escapeICS=s=>String(s).replace(/\\/g,"\\\\").replace(/\r?\n/g,"\\n").replace(/,/g,"\\,").replace(/;/g,"\\;");
  const stamp=new Date().toISOString().replace(/[-:]/g,"").replace(/\.\d{3}Z$/,"Z");
  const ics=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Gullak//Repayment reminders//EN","BEGIN:VEVENT","UID:"+"payment-"+a.id+"-"+a.due_date+"@gullak","DTSTAMP:"+stamp,"DTSTART;VALUE=DATE:"+a.due_date.replaceAll("-",""),"SUMMARY:"+escapeICS("Credit repayment: "+a.name),"DESCRIPTION:"+escapeICS("Review and pay remaining dues: "+money(a.due)),"END:VEVENT","END:VCALENDAR",""].join("\r\n");
  const url=URL.createObjectURL(new Blob([ics],{type:"text/calendar;charset=utf-8"}));const link=document.createElement("a");link.href=url;link.download="gullak-repayment.ics";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify("Calendar reminder downloaded.");
}
async function logout(){try{await api("/auth/logout",{method:"POST"});session=null;data=null;planResult=null;modal.close();history.replaceState(null,"","/");showAuth();}catch(e){notify(e.message);}}
document.addEventListener("click",e=>{
  const btn=e.target.closest("[data-action]");if(!btn)return;const id=Number(btn.dataset.id);
  switch(btn.dataset.action){
    case"toggle-auth":authMode=authMode==="register"?"login":"register";showAuth();break;
    case"logout":void logout();break;
    case"close":modal.close();break;
    case"new-account":accountDialog();break;
    case"edit-account":accountDialog(id);break;
    case"payment":paymentDialog(id);break;
    case"new-score":scoreDialog();break;
    case"go-plan":location.hash="plan";break;
    case"calendar":calendar(id);break;
    case"change-password":openDialog("Change password","This signs out your other sessions.",`<form data-form="password" class="form-stack">${field("Current password","current_password",'type="password" required minlength="12" maxlength="128" autocomplete="current-password"')}${field("New password","new_password",'type="password" required minlength="12" maxlength="128" autocomplete="new-password"')}${errorBox()}${formFooter("Change password")}</form>`);break;
    case"delete-payment":confirmation("Remove repayment record?","The existing balance will stay unchanged. If necessary, edit the account using your latest lender statement.","delete-payment",id);break;
    case"delete-score":confirmation("Remove score record?","This removes the selected report entry from your history.","delete-score",id);break;
    case"delete-credit":confirmation("Remove credit account?","This removes the account from your calculations. Its recorded repayment history is retained.","delete-credit",id);break;
    case"delete-profile":openDialog("Delete your workspace?","This action is permanent. Export your data first if you want to keep a copy.",`<form data-form="delete-profile">${field("Confirm password","password",'type="password" required autocomplete="current-password"')}${errorBox()}<div class="form-footer">${button("Cancel","close","secondary")}<button type="submit" class="danger">Delete permanently</button></div></form>`);break;
  }
});
document.addEventListener("input", e=>{
  if (e.target.closest('form[data-form="plan"]')) {
    planResult=null;
    const output=document.querySelector("#plan-output");
    if(output) output.innerHTML=sectionHead("Your repayment allocation")+empty("Calculate your updated plan","Your budget or target has changed. Calculate again to see the new allocation.");
  }
});
document.addEventListener("change",e=>{
  if(e.target.id==="kind")toggleLimit();
  if(e.target.id==="bureau-filter"){bureauFilter=e.target.value;render();}
});
window.addEventListener("hashchange",()=>{if(session&&data){modal.close();render();window.scrollTo(0,0);}});
document.addEventListener("submit",e=>{
  const form=e.target.closest("form[data-form]");if(!form)return;e.preventDefault();
  const f=Object.fromEntries(new FormData(form));const id=form.dataset.id,version=Number(form.dataset.version),kind=form.dataset.form;
  const submitIntent=e.submitter?.value;
  void busy(form,async()=>{
    if(kind==="login"||kind==="register"){
      session=await api("/auth/"+kind,{method:"POST",body:f});authMode="login";bureauFilter="CIBIL";await load();return;
    }
    if(kind==="account"){
      const body={name:f.name,kind:f.kind,balance:paise(f.balance),credit_limit:f.kind==="card"?paise(f.credit_limit):null,due:paise(f.due),due_date:f.due_date||null,as_of:f.as_of};
      if(id)body.version=version;
      await api("/accounts"+(id?"/"+id:""),{method:id?"PUT":"POST",body});planResult=null;modal.close();await load();notify(id?"Account updated.":"Credit account added.");return;
    }
    if(kind==="payment"){
      const body={version,amount:paise(f.amount),paid_on:f.paid_on,balance:paise(f.balance),due:paise(f.due),due_date:f.due_date||null,as_of:f.as_of};
      const fingerprint=JSON.stringify(body);
      if(form.dataset.fingerprint!==fingerprint){form.dataset.key=randomKey();form.dataset.fingerprint=fingerprint;}
      body.request_key=form.dataset.key;
      await api("/accounts/"+id+"/payments",{method:"POST",body});planResult=null;modal.close();await load();notify("Repayment recorded and account updated.");return;
    }
    if(kind==="score"){
      await api("/scores",{method:"POST",body:{bureau:f.bureau,score:Number(f.score),observed_on:f.observed_on}});
      bureauFilter=f.bureau;modal.close();await load();notify("Reported score saved.");return;
    }
    if(kind==="plan"){
      const save=submitIntent==="save";const body={budget:paise(f.budget),target:Number(f.target)};
      planResult=await api("/plan",{method:save?"PUT":"POST",body});
      if(save){data.preferences.budget=body.budget;data.preferences.target=body.target;data.saved_plan=planResult;notify("Budget preferences saved.");}
      drawPlan(planResult);return;
    }
    if(kind==="review"){await api("/review",{method:"PUT",body:{review_date:f.review_date||null}});await load();notify("Review date saved.");return;}
    if(kind==="password"){session=await api("/auth/password",{method:"PUT",body:f});modal.close();await load();notify("Password changed.");return;}
    if(kind==="delete-score"||kind==="delete-credit"||kind==="delete-payment"){
      await api(({ "delete-score":"/scores/", "delete-credit":"/accounts/", "delete-payment":"/payments/" })[kind]+id,{method:"DELETE"});planResult=null;modal.close();await load();notify("Record removed.");return;
    }
    if(kind==="delete-profile"){await api("/profile",{method:"DELETE",body:{password:f.password}});session=null;data=null;planResult=null;modal.close();history.replaceState(null,"","/");showAuth();notify("Your workspace was deleted.");}
  });
});
async function start(){
  try{session=await api("/auth/me");await load();}
  catch(e){session=null;showAuth();if(e.message!=="Sign in to continue.")notify(e.message);}
}
void start();
