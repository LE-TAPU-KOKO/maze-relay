const el=id=>document.getElementById(id);
const messages = el("status");
let role, reviewed;
async function api(path,body) {
  const response = await fetch("/api/"+path,body===undefined ? {} : {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  });
  const data = await response.json();
  if(!response.ok) throw Error(typeof data.detail==="string" ? data.detail : "Check your input.");
  return data;
}
function clearReview() {
  reviewed=undefined;
  el("proposal").hidden=true;
  el("decision").hidden=true;
  el("decision").reset();
}
async function refresh() {
  const data=await api("session");
  role=data.role;
  el("role").textContent=role==="operator" ? "Operator access" : "Reviewer access";
  el("preview").elements.study.replaceChildren(...data.studies.map(study=>new Option(study,study)));
  el("preview").querySelector("button").disabled=!data.studies.length;
  el("login").hidden=true;
  el("work").hidden=false;
}
function submit(id,run) {
  el(id).addEventListener("submit",async event=>{
    event.preventDefault();
    const form=event.currentTarget, button=form.querySelector("button");
    button.disabled=true;
    messages.textContent="";
    try { await run(Object.fromEntries(new FormData(form))); }
    catch(error) { messages.textContent=error.message; }
    finally { button.disabled=false; }
  });
}
submit("login",async data=>{
  try { await api("session",data);await refresh(); }
  finally { el("login").reset(); }
});
submit("preview",async data=>{
  clearReview();
  reviewed=await api("proposal",data);
  el("proposal").textContent=JSON.stringify(reviewed,null,2);
  el("proposal").hidden=false;
  el("decision").hidden=role!=="operator";
});
el("preview").addEventListener("change",clearReview);
submit("decision",async ({digest})=>{
  if(!reviewed || digest!==reviewed.approval) throw Error("The digest must match the current preview.");
  const result=await api("decision",{study:reviewed.study,action:reviewed.action,digest});
  clearReview();
  el("proposal").textContent=JSON.stringify(result.observed,null,2);
  el("proposal").hidden=false;
  messages.textContent="Native change verified.";
});
el("logout").addEventListener("click",async ()=>{
  try { await api("logout",{});clearReview();el("work").hidden=true;el("login").hidden=false;messages.textContent="Signed out."; }
  catch(error) { messages.textContent=error.message; }
});
refresh().catch(()=>{});
