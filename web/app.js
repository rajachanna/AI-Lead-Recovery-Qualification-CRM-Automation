/* LeadRescue — consent-first local CRM and fictional public preview */
(()=>{
"use strict";
const $=id=>document.getElementById(id),esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const uid=()=>globalThis.crypto?.randomUUID?.()||"sample-"+Date.now().toString(36)+Math.random().toString(36).slice(2);
const now=()=>new Date().toISOString(),date=()=>now().slice(0,10);
const fmt=s=>new Date(s).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"});
const stages=["new","contacted","qualified","booked","won","lost"],titles={overview:"Overview",leads:"Lead inbox",pipeline:"CRM pipeline",followups:"Follow-up queue",appointments:"Appointments",activity:"Audit activity",settings:"Integrations & settings"};
let mode="preview",aiEnabled=false,leads=[],tasks=[],appointments=[],events=[],lastFocus=null;
const storageKey="nextgen-leadrescue-v1-fictional";
function toast(s){const e=$("toast");e.textContent=s;e.classList.add("show");clearTimeout(toast.timer);toast.timer=setTimeout(()=>e.classList.remove("show"),3500)}
function badge(s){return '<span class="status '+esc(s)+'">'+esc(s.replaceAll("_"," "))+'</span>'}
function initials(s){return String(s||"").split(" ").slice(0,2).map(x=>x[0]||"").join("").toUpperCase()}
function score(d){
 let n=8,r=["Urgency: "+d.urgency.replaceAll("_"," ")];n+=({today:35,this_week:26,this_month:14,researching:4})[d.urgency]||0;
 if(d.budget>=5000){n+=27;r.push("High stated budget")}else if(d.budget>=1500){n+=20;r.push("Mid stated budget")}else if(d.budget>=500){n+=12;r.push("Stated project budget")}
 if(d.service){n+=10;r.push("Service specified")}if(d.message.length>=40){n+=9;r.push("Detailed inquiry")}
 if(d.email&&d.phone){n+=8;r.push("Multiple contact methods")}if(["website","referral"].includes(d.source)){n+=4;r.push("Direct/referral inquiry")}
 return {score:Math.min(n,100),priority:n>=70?"hot":n>=40?"warm":"cold",reasons:r}
}
function sample(){
 const data=[
 ["l1","Sophia Bennett","sophia@example.test","+14155550101","Roof replacement",8500,"today","website","qualified",true],
 ["l2","James Turner","james@example.test","+14155550102","HVAC repair",2400,"today","referral","new",true],
 ["l3","Olivia Parker","olivia@example.test","+14155550103","Kitchen renovation",6100,"this_week","instagram","contacted",true],
 ["l4","Ethan Brooks","ethan@example.test","+14155550104","Plumbing estimate",650,"this_month","facebook","new",false],
 ["l5","Ava Collins","ava@example.test","+14155550105","Bathroom remodeling",3200,"this_month","website","booked",true],
 ["l6","Noah Harris","noah@example.test","+14155550106","Roof inspection",1200,"researching","other","won",false],
 ["l7","Mia Wilson","mia@example.test","+14155550107","HVAC maintenance",250,"researching","website","lost",false]];
 const ls=data.map((x,i)=>{const d={id:x[0],name:x[1],email:x[2],phone:x[3],service:x[4],budget:x[5],urgency:x[6],source:x[7],stage:x[8],consent_email:x[9],consent_sms:false,opted_out:false,
 message:"I would like a detailed estimate and information about "+x[4].toLowerCase()+". Please let me know the next steps.",created_at:new Date(Date.now()-3600000*(i+1)*6).toISOString()};return {...d,...score(d)}});
 const draft=(l,step,minutes,status="scheduled")=>({id:uid(),lead_id:l.id,name:l.name,priority:l.priority,email:l.email,phone:l.phone,step,channel:"email",due_at:new Date(Date.now()+minutes*60000).toISOString(),subject:step===1?"Thanks for reaching out":"Following up on your inquiry",draft:"Hi "+l.name+", thank you for your inquiry about "+l.service+". Would you like to discuss your requirements? Reply whenever convenient.",status,created_at:now()});
 const ts=[draft(ls[1],1,15,"completed"),draft(ls[1],2,1440),draft(ls[1],3,4320),draft(ls[2],1,15)];
 const ap=[{id:uid(),lead_id:"l5",name:"Ava Collins",service:"Bathroom remodeling",requested_at:new Date(Date.now()+2*86400000).toISOString(),note:"Morning consultation preferred",status:"requested"}];
 const ev=[{id:uid(),action:"lead_captured",lead_id:"l1",details:"Fictional hot lead captured",occurred_at:now()},{id:uid(),action:"followups_drafted",lead_id:"l2",details:"Sample email drafts created; nothing sent",occurred_at:now()}];
 return {leads:ls,tasks:ts,appointments:ap,events:ev}
}
function persist(){if(mode==="preview")try{localStorage.setItem(storageKey,JSON.stringify({leads,tasks,appointments,events}))}catch(_){}}
function preview(){let d;try{d=JSON.parse(localStorage.getItem(storageKey)||"null")}catch(_){}
 if(!d||!["leads","tasks","appointments","events"].every(k=>Array.isArray(d[k])))d=sample();
 mode="preview";({leads,tasks,appointments,events}=d);
 $("connection").classList.add("offline");$("connection").innerHTML="<i></i> FICTIONAL PREVIEW";$("overview-live").textContent="FICTIONAL SAMPLE DATA";render();
}
async function api(path,opts){const r=await fetch("./api"+path,opts),d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.detail||"Request failed ("+r.status+")");return d}
async function refresh(){const results=await Promise.all([api("/leads"),api("/followups"),api("/appointments"),api("/events")]);leads=results[0].leads;tasks=results[1].followups;appointments=results[2].appointments;events=results[3].events;render()}
async function boot(){try{const h=await api("/health");if(!h.ok)throw Error("Offline");mode="backend";aiEnabled=h.llm_configured;$("connection").innerHTML="<i></i> LOCAL API ACTIVE";$("overview-live").textContent="REAL LOCAL WORKSPACE";await refresh()}catch(_){preview()}$("ai-provider-status").textContent=aiEnabled?"✓ Server AI provider configured":"○ Not configured";if(location.hash.slice(1))navigate(location.hash.slice(1))}
function navigate(v){if(!titles[v])v="overview";document.querySelectorAll(".view").forEach(x=>x.classList.toggle("active",x.id==="view-"+v));document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.view===v));$("breadcrumb").textContent=titles[v];if(location.hash!=="#"+v)history.replaceState(null,"","#"+v);window.scrollTo(0,0)}
function render(){
 const count=s=>leads.filter(l=>l.stage===s).length;
 $("metric-total").textContent=leads.length;$("metric-hot").textContent=leads.filter(x=>x.priority==="hot").length;$("metric-followups").textContent=tasks.filter(x=>x.status==="scheduled").length;$("metric-bookings").textContent=appointments.length;
 $("nav-leads").textContent=leads.length;$("nav-tasks").textContent=tasks.filter(x=>x.status==="scheduled").length;$("leads-count").textContent=leads.length;$("tasks-count").textContent=tasks.length;
 $("priority-leads").innerHTML=[...leads].sort((a,b)=>b.score-a.score).slice(0,4).map(l=>'<div class="lead-row"><span class="lead-avatar">'+esc(initials(l.name))+'</span><span class="lead-main"><b>'+esc(l.name)+'</b><small>'+esc(l.service)+' · '+esc(l.source)+'</small></span><span class="score '+esc(l.priority)+'">'+l.score+' pts</span><button class="row-button" data-lead="'+esc(l.id)+'">View ↗</button></div>').join("")||'<p class="empty">No leads yet. Capture your first inquiry.</p>';
 $("stage-bars").innerHTML=stages.map(s=>'<div><div class="stage-bar-head"><strong>'+esc(s)+'</strong><small>'+count(s)+'</small></div><div class="stage-track"><div class="stage-fill" style="width:'+(count(s)/Math.max(leads.length,1)*100)+'%"></div></div></div>').join("");
 renderLeads();renderPipeline();renderTasks();renderAppointments();renderEvents();
}
function renderLeads(){const q=$("lead-search").value.trim().toLowerCase(),p=$("lead-priority").value;const ls=leads.filter(l=>(p==="all"||l.priority===p)&&[l.name,l.email,l.phone,l.service,l.source].some(x=>String(x).toLowerCase().includes(q)));
 $("lead-rows").innerHTML=ls.map(l=>'<tr><td><strong class="table-strong">'+esc(l.name)+'</strong><span class="table-sub">'+esc(l.email||l.phone)+'</span></td><td>'+esc(l.service||"—")+'</td><td>'+esc(l.source)+'</td><td><span class="score '+esc(l.priority)+'">'+l.score+' · '+esc(l.priority)+'</span></td><td>'+badge(l.stage)+'</td><td><button class="row-button" data-lead="'+esc(l.id)+'">View ↗</button></td></tr>').join("")||'<tr><td colspan="6" class="empty">No matching leads</td></tr>';
}
function renderPipeline(){$("kanban").innerHTML=stages.map(s=>'<div class="kanban-col"><div class="kanban-head"><b>'+esc(s)+'</b><span>'+leads.filter(l=>l.stage===s).length+'</span></div>'+ (leads.filter(l=>l.stage===s).map(l=>'<article class="kanban-card"><b>'+esc(l.name)+'</b><small>'+esc(l.service)+' · '+esc(l.source)+'</small><div class="kanban-footer"><span class="score '+esc(l.priority)+'">'+l.score+' pts</span><button data-lead="'+esc(l.id)+'">Manage ↗</button></div></article>').join("")||'<p class="empty">No leads here</p>')+'</div>').join("")}
function renderTasks(){$("task-list").innerHTML=tasks.map(t=>'<article class="task-card"><span class="recent-icon">◷</span><span><b>'+esc(t.name)+' · '+esc(t.subject)+'</b><small>'+esc(t.channel.toUpperCase())+' draft · Step '+t.step+' · '+fmt(t.due_at)+'</small><p>'+esc(t.draft)+'</p></span><div class="task-actions">'+badge(t.status)+(t.status==="scheduled"?'<button data-complete="'+esc(t.id)+'">Mark complete</button>':'')+'</div></article>').join("")||'<p class="empty">No follow-up drafts. Open a consented lead to plan one.</p>'}
function renderAppointments(){$("appointment-list").innerHTML=appointments.map(a=>'<div class="request-item"><span class="recent-icon">▤</span><span><b>'+esc(a.name)+'</b><small>'+esc(a.service)+' · '+fmt(a.requested_at)+' · '+esc(a.note||"No note")+'</small></span><span class="status warm">requested only</span></div>').join("")||'<p class="empty">No appointment requests yet.</p>'}
function renderEvents(){$("audit-list").innerHTML=events.map(e=>{const lead=leads.find(l=>l.id===e.lead_id);return '<div class="audit-row"><span class="audit-symbol">⌁</span><span><strong>'+esc(e.action.replaceAll("_"," "))+' · '+esc(lead?.name||"Lead")+'</strong><small>'+esc(e.details||"")+'</small></span><time>'+fmt(e.occurred_at)+'</time></div>'}).join("")||'<p class="empty">No events recorded yet.</p>'}
function modal(title,html,label="LEAD WORKFLOW"){lastFocus=document.activeElement;$("modal-title").textContent=title;$("modal-label").textContent=label;$("modal-content").innerHTML=html;$("modal-backdrop").hidden=false;document.body.style.overflow="hidden";$("modal-content").querySelector("input,select,button")?.focus()}
function close(){$("modal-backdrop").hidden=true;document.body.style.overflow="";lastFocus?.focus?.()}
function captureForm(){
 modal("Capture a new inquiry",'<p class="modal-intro">All contact permissions start off. The business must document customer consent before preparing any outreach.</p><form id="capture-form" class="form-fields">'+
 '<label>Full name<input name="name" maxlength="120" required placeholder="Customer full name"></label>'+
 '<label>Email<input name="email" type="email" maxlength="180" placeholder="contact@example.com"></label>'+
 '<label>Phone<input name="phone" maxlength="40" placeholder="+14155550123"></label>'+
 '<label>Requested service<input name="service" maxlength="120" placeholder="e.g. roof repair"></label>'+
 '<label>Source<select name="source">'+["website","referral","facebook","instagram","whatsapp","missed_call","manual","other"].map(s=>'<option value="'+s+'">'+s.replaceAll("_"," ")+'</option>').join("")+'</select></label>'+
 '<label>Urgency<select name="urgency"><option value="today">Today</option><option value="this_week">This week</option><option value="this_month" selected>This month</option><option value="researching">Just researching</option></select></label>'+
 '<label>Estimated budget (USD)<input name="budget" type="number" min="0" max="10000000" step="1" value="1500"></label>'+
 '<label class="field-wide">Inquiry details<textarea name="message" maxlength="2000" placeholder="What did the customer ask for?"></textarea></label>'+
 '<label class="field-wide checkbox-label"><input name="consent_email" type="checkbox"> Customer expressly consented to email follow-ups</label>'+
 '<label class="field-wide checkbox-label"><input name="consent_sms" type="checkbox"> Customer expressly consented to SMS follow-ups</label>'+
 '<div id="form-error" class="form-error"></div><div class="form-actions field-wide"><button type="button" class="btn btn-secondary" data-action="cancel">Cancel</button><button type="submit" class="btn btn-primary">Save & score lead →</button></div></form>',"NEW LEAD");
 $("capture-form").addEventListener("submit",async ev=>{
  ev.preventDefault();const form=ev.currentTarget,x=Object.fromEntries(new FormData(form)),btn=form.querySelector('[type="submit"]');btn.disabled=true;
  const data={name:x.name.trim(),email:(x.email||"").trim(),phone:(x.phone||"").trim(),source:x.source,service:(x.service||"").trim(),urgency:x.urgency,budget:Number(x.budget||0),message:(x.message||"").trim(),consent_email:!!x.consent_email,consent_sms:!!x.consent_sms};
  try{
   let result;
   if(mode==="backend"){result=await api("/leads",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});await refresh()}
   else{
    const email=data.email.toLowerCase(),phone=data.phone.replace(/[\s().-]/g,"");
    if(!email&&!phone)throw Error("Email or phone is required");
    if(email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))throw Error("Invalid email");
    if(phone&&!/^\+?\d{8,15}$/.test(phone))throw Error("Invalid phone number");
    const old=leads.find(l=>(email&&l.email===email)||(phone&&l.phone===phone));
    if(old)result={duplicate:true,lead:old};
    else{
     const lead={...data,email,phone,id:uid(),stage:"new",opted_out:false,created_at:now(),...score(data)};
     leads.unshift(lead);events.unshift({id:uid(),action:"lead_captured",lead_id:lead.id,details:"Fictional sample captured; no outreach sent",occurred_at:now()});
     result={lead,duplicate:false};persist();render();
    }
   }
   close();navigate("leads");toast(result.duplicate?"Existing contact found; duplicate not created.":"Lead captured and scored.");
  }catch(e){$("form-error").textContent=e.message}finally{btn.disabled=false}
 });
}
function openLead(id){
 const l=leads.find(x=>x.id===id);if(!l)return;
 const fields=[["EMAIL",l.email||"Not provided"],["PHONE",l.phone||"Not provided"],["SERVICE",l.service||"Unspecified"],["SOURCE",l.source],["URGENCY",l.urgency],["BUDGET",l.budget?"$"+Number(l.budget).toLocaleString():"Not stated"]];
 const details='<div class="detail-grid">'+fields.map(([a,b])=>'<div><small>'+esc(a)+'</small><strong>'+esc(b)+'</strong></div>').join("")+'</div>';
 const reason='<div class="fake-signal"><strong>'+l.score+'/100 · '+esc(l.priority.toUpperCase())+'</strong> Transparent rule-based lead qualification (not an AI prediction).</div><p class="modal-intro">'+l.reasons.map(x=>esc(x)).join(" · ")+'</p>';
 const stage='<label class="field-wide" style="display:block;margin-top:14px;font-size:10px;font-weight:800;color:#66778e">CRM stage<select class="compact-select" id="stage-select">'+stages.map(s=>'<option value="'+s+'" '+(l.stage===s?"selected":"")+'>'+s.charAt(0).toUpperCase()+s.slice(1)+'</option>').join("")+'</select></label>';
 const consent='<p class="modal-intro">Email consent: <b>'+(l.consent_email?"Yes":"No")+'</b> · SMS consent: <b>'+(l.consent_sms?"Yes":"No")+'</b> · Opted out: <b>'+(l.opted_out?"Yes":"No")+'</b></p>';
 const act='<div class="modal-actions"><button class="btn btn-primary" data-update-stage="'+esc(l.id)+'">Update stage</button><button class="btn btn-secondary" data-plan="'+esc(l.id)+'" '+(l.opted_out||(!l.consent_email&&!l.consent_sms)||["won","lost","booked"].includes(l.stage)?"disabled":"")+'>Plan follow-ups</button><button class="btn btn-secondary" data-appointment="'+esc(l.id)+'">Request appointment</button>'+(l.opted_out?'':'<button class="btn btn-danger" data-optout="'+esc(l.id)+'">Opt out</button>')+'</div>';
 const ai=aiEnabled&&!l.opted_out&&(l.consent_email||l.consent_sms)?'<div class="modal-actions"><button class="btn btn-secondary" data-ai="'+esc(l.id)+'">✦ Suggest AI draft (review only)</button></div>':"";
 modal(l.name,reason+details+'<div class="detail-note">'+esc(l.message||"No inquiry notes")+'</div>'+stage+consent+act+ai,"CONTACT & QUALIFICATION");
}
async function updateStage(id){
 const val=$("stage-select")?.value;
 try{
  if(mode==="backend"){await api("/leads/"+encodeURIComponent(id)+"/stage",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({stage:val})});await refresh()}
  else{
   const l=leads.find(x=>x.id===id);if(!l)throw Error("Lead not found");
   const old=l.stage;l.stage=val;
   if(["won","lost","booked"].includes(val))tasks.filter(t=>t.lead_id===id&&t.status==="scheduled").forEach(t=>t.status="canceled");
   events.unshift({id:uid(),action:"stage_changed",lead_id:id,details:old+" → "+val,occurred_at:now()});persist();render();
  }
  toast("Pipeline stage updated.");openLead(id);
 }catch(e){toast(e.message)}
}
function planForm(id){
 const l=leads.find(x=>x.id===id);if(!l)return;
 modal("Plan follow-ups",'<p class="modal-intro">This will create three scheduled message drafts. You must review and separately deliver with an authorized provider. No email, SMS or WhatsApp message will be sent.</p>'+
 '<form class="form-fields" id="plan-form"><label class="field-wide">Allowed channel<select name="channel">'+
 (l.consent_email&&l.email?'<option value="email">Email (consented)</option>':"")+
 (l.consent_sms&&l.phone?'<option value="sms">SMS (consented)</option>':"")+
 '</select></label><p class="form-help field-wide">Sequence: after 15 minutes, 1 day and 3 days. One sequence per lead. Opt-outs cancel pending tasks.</p><div id="form-error" class="form-error"></div><div class="form-actions field-wide"><button type="button" class="btn btn-secondary" data-action="cancel">Cancel</button><button type="submit" class="btn btn-primary">Create draft reminders</button></div></form>',"CONSENT-FIRST FOLLOW-UP");
 $("plan-form").addEventListener("submit",async ev=>{
  ev.preventDefault();const btn=ev.currentTarget.querySelector('[type="submit"]');btn.disabled=true;const channel=String(new FormData(ev.currentTarget).get("channel")||"");
  try{
   if(mode==="backend"){await api("/leads/"+encodeURIComponent(id)+"/followups",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({channel})});await refresh()}
   else{
    if(l.opted_out||!l["consent_"+channel]||!(channel==="email"?l.email:l.phone))throw Error("Documented consent is required");
    if(tasks.some(t=>t.lead_id===id))throw Error("This lead already has a follow-up sequence");
    if(["booked","won","lost"].includes(l.stage))throw Error("This lead is not eligible");
    for(const [step,mins] of [[1,15],[2,1440],[3,4320]]){
     tasks.push({id:uid(),lead_id:id,name:l.name,priority:l.priority,email:l.email,phone:l.phone,
       step,channel,due_at:new Date(Date.now()+mins*60000).toISOString(),
       subject:step===1?"Thanks for reaching out":step===2?"Checking in on your inquiry":"Any questions before we close your inquiry?",
       draft:"Hi "+l.name+", thanks for asking about "+(l.service||"our services")+". Would you like to discuss your requirements? Reply whenever convenient.",
       status:"scheduled",created_at:now()});
    }
    events.unshift({id:uid(),action:"followups_drafted",lead_id:id,details:"Three fictional "+channel+" drafts created; nothing sent",occurred_at:now()});persist();render();
   }
   close();navigate("followups");toast("Three drafts created. No messages sent.");
  }catch(e){$("form-error").textContent=e.message}finally{btn.disabled=false}
 });
}
async function completeTask(id){
 try{
  if(mode==="backend"){await api("/followups/"+encodeURIComponent(id)+"/complete",{method:"POST"});await refresh()}
  else{
   const f=tasks.find(x=>x.id===id);if(!f||f.status!=="scheduled")throw Error("This draft cannot be marked complete");
   f.status="completed";events.unshift({id:uid(),action:"followup_marked_complete",lead_id:f.lead_id,details:"Manually marked complete; delivery not verified",occurred_at:now()});persist();render();
  }
  toast("Marked reviewed manually. External delivery was not verified.");
 }catch(e){toast(e.message)}
}
async function optout(id){
 if(!confirm("Opt this lead out and cancel all remaining follow-up drafts?"))return;
 try{
  if(mode==="backend"){await api("/leads/"+encodeURIComponent(id)+"/opt-out",{method:"POST"});await refresh()}
  else{
   const l=leads.find(x=>x.id===id);l.opted_out=true;l.consent_email=false;l.consent_sms=false;
   tasks.filter(x=>x.lead_id===id&&x.status==="scheduled").forEach(x=>x.status="canceled");
   events.unshift({id:uid(),action:"lead_opted_out",lead_id:id,details:"Remaining drafts canceled",occurred_at:now()});persist();render();
  }
  toast("Opt-out recorded. Drafts canceled.");openLead(id);
 }catch(e){toast(e.message)}
}
function appointmentForm(id){
 const l=leads.find(x=>x.id===id);if(!l)return;
 const future=new Date(Date.now()+2*86400000);
 const local=new Date(future.getTime()-future.getTimezoneOffset()*60000).toISOString().slice(0,16);
 modal("Appointment request for "+l.name,'<p class="modal-intro">This records a requested time only. It does not create a booking, send an invitation or notify the prospect.</p>'+
 '<form class="form-fields" id="appointment-form"><label class="field-wide">Preferred date and time<input name="requested_at" type="datetime-local" value="'+local+'" required></label>'+
 '<label class="field-wide">Notes<textarea name="note" maxlength="500" placeholder="Time preferences, questions or context"></textarea></label><div id="form-error" class="form-error"></div>'+
 '<div class="form-actions field-wide"><button type="button" class="btn btn-secondary" data-action="cancel">Cancel</button><button type="submit" class="btn btn-primary">Save appointment request</button></div></form>',"UNCONFIRMED REQUEST");
 $("appointment-form").addEventListener("submit",async ev=>{
  ev.preventDefault();const f=ev.currentTarget,v=Object.fromEntries(new FormData(f)),btn=f.querySelector('[type="submit"]');btn.disabled=true;
  try{
   const moment=new Date(v.requested_at);if(isNaN(+moment)||moment<=new Date()||moment>new Date(Date.now()+365*86400000))throw Error("Choose a future date within one year");
   if(mode==="backend"){await api("/leads/"+encodeURIComponent(id)+"/appointments",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({requested_at:moment.toISOString(),note:v.note||""})});await refresh()}
   else{appointments.push({id:uid(),lead_id:id,name:l.name,service:l.service,requested_at:moment.toISOString(),note:v.note||"",status:"requested"});
    events.unshift({id:uid(),action:"appointment_requested",lead_id:id,details:"Fictional request only; no invitation or calendar booking",occurred_at:now()});persist();render()}
   close();navigate("appointments");toast("Appointment request saved, not confirmed.");
  }catch(e){$("form-error").textContent=e.message}finally{btn.disabled=false}
 });
}
async function showAi(id){
 try{
  const result=await api("/leads/"+encodeURIComponent(id)+"/ai-draft",{method:"POST"});
  modal("Optional AI draft",'<p class="modal-intro">This model suggestion was generated by the configured provider. It has not been sent. Review the wording, accuracy and customer consent before any separate outreach.</p><div class="detail-note">'+esc(result.draft)+'</div><div class="modal-actions"><button class="btn btn-secondary" data-action="cancel">Close</button></div>',"UNSENT SUGGESTION");
 }catch(e){toast(e.message)}
}
document.body.addEventListener("click",ev=>{
 const view=ev.target.closest("[data-view]");if(view){navigate(view.dataset.view);return}
 const a=ev.target.closest("[data-action]");if(a){if(a.dataset.action==="capture")captureForm();else if(a.dataset.action==="cancel")close();return}
 const lead=ev.target.closest("[data-lead]");if(lead){openLead(lead.dataset.lead);return}
 const step=ev.target.closest("[data-update-stage]");if(step){updateStage(step.dataset.updateStage);return}
 const plan=ev.target.closest("[data-plan]");if(plan){planForm(plan.dataset.plan);return}
 const appt=ev.target.closest("[data-appointment]");if(appt){appointmentForm(appt.dataset.appointment);return}
 const opt=ev.target.closest("[data-optout]");if(opt){optout(opt.dataset.optout);return}
 const complete=ev.target.closest("[data-complete]");if(complete){completeTask(complete.dataset.complete);return}
 const ai=ev.target.closest("[data-ai]");if(ai){showAi(ai.dataset.ai);return}
});
$("lead-search").addEventListener("input",renderLeads);$("lead-priority").addEventListener("change",renderLeads);
$("modal-close").addEventListener("click",close);$("modal-backdrop").addEventListener("click",e=>{if(e.target===$("modal-backdrop"))close()});
window.addEventListener("keydown",e=>{if(e.key==="Escape"&&!$("modal-backdrop").hidden)close()});
window.addEventListener("hashchange",()=>navigate(location.hash.slice(1)));
$("reset-demo").addEventListener("click",()=>{if(mode==="backend"){toast("Local backend data cannot be reset using the sample control.");return}
 if(!confirm("Restore all fictional sample leads, drafts and appointments?"))return;
 ({leads,tasks,appointments,events}=sample());persist();render();navigate("overview");toast("Fictional demo restored.")});
boot();
})();
