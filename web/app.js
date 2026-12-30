const $=id=>document.getElementById(id), dialog=document.querySelector('dialog')
const icon=name=>'<i data-lucide="'+name+'"></i>'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const agent=s=>s.replace(/Agent$/,'').replace(/([a-z])([A-Z])/g,'$1 $2')
let state, selected=0, log=false, busy=false, pending
function draw(canvas,w){
  canvas.width=520; canvas.height=206
  const c=canvas.getContext('2d')
  function rect(x,y,a,b,color){c.fillStyle=color;c.fillRect(x,y,a,b)}
  function circle(x,y,r,color){c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=color;c.fill()}
  rect(0,186,520,6,'#899ea5');rect(0,196,520,3,'#bbc9ce')
  for(const x of [82,140,380,438]){
    circle(x,161,26,'#203841');circle(x,161,17,'#768b91');circle(x,161,8,'#273e47')
  }
  rect(0,129,520,12,'#233940');rect(23,110,474,41,'#203941')
  rect(23,111,474,8,'#526e75')
  for(let x=42;x<495;x+=54)rect(x,120,6,26,'#647a80')
  rect(62,129,32,7,'#ffbc50');rect(426,129,32,7,'#ffbc50')
  const n=w.products.length
  w.products.forEach((p,i)=>{
    const x=260+(i-(n-1)/2)*106
    const g=c.createLinearGradient(0,12,0,110)
    for(const [v,col] of [[0,'#70878c'],[.23,'#dce6e6'],[.58,'#81969e'],[1,'#304b55']])g.addColorStop(v,col)
    rect(x-12,15,28,96,g);circle(x+16,63,48,g)
    rect(x-1,15,10,96,'#138e79')
    circle(x-12,63,49,'#3c5963');circle(x-12,63,46,g)
    for(let r=43;r>14;r-=5){c.beginPath();c.arc(x-12,63,r,0,Math.PI*2);c.strokeStyle='#50697299';c.lineWidth=1.5;c.stroke()}
    circle(x-12,63,16,'#c9d9dc');circle(x-12,63,13,'#243f48')
  })
}
async function request(payload){
  const r=await fetch('/api/review',payload?{method:'POST',headers:{'Content-Type':'application/json','X-Review':'local'},
    body:JSON.stringify({id:state.id,version:state.version,status:state.status,...payload})}:{})
  const result=await r.json()
  if(!r.ok)throw Error(result.error)
  return result
}
function render(){
  const s=state, w=s.wagons[selected], rows=s.candidates, choice=s.decision.selected_candidate
  const weight=s.wagons.reduce((sum,x)=>sum+x.current_weight_tonne,0)
  const max=s.wagons.reduce((sum,x)=>sum+x.max_weight_tonne,0)
  const count=s.wagons.reduce((sum,x)=>sum+x.products.length,0)
  const retained=s.wagons.filter(x=>JSON.stringify(s.impact?.before?.[x.wagon_id])===JSON.stringify(x.products.map(p=>p.material_no).sort())).map(x=>x.wagon_id)
  const status={pending_approval:'Awaiting review',active:'Approved',blocked:'Replan required',rejected:'Returned'}[s.status]
  const metric=(i,k,val)=>'<div class="metric">'+icon(i)+k+'<b>'+val+'</b></div>'
  const button=(op,i,label,style='')=>'<button class="'+style+'" data-op="'+op+'">'+icon(i)+label+'</button>'
  $('overview').classList.toggle('on',!log);$('history').classList.toggle('on',log)
  const top='<div class="row"><div><div class="actions"><h1>'+(log?'Activity log':'Loading plan')+'</h1>'+
    (log?'':'<span class="pill '+(s.status==='active'?'':'wait')+'">'+status+'</span>')+
    '</div><p>'+(log?'Review decisions and planning events · Local time':'SL-'+s.id.slice(5,13).toUpperCase()+' &nbsp; / &nbsp; Version '+s.version+' &nbsp; / &nbsp; Sydney &nbsp; / &nbsp; Demo batch')+
    '</p></div><div class="actions">'+button('refresh','refresh-cw','Refresh')+(log?'':button('new','plus','New batch','primary'))+'</div></div>'
  if(log){
    $('screen').innerHTML=top+'<div class="box scroll"><table id="historyTable"><tr><th>Time</th><th>Plan</th><th>Event</th><th>Actor</th><th>Notes</th></tr>'+
    s.history.map(h=>'<tr>'+[new Date(h.time).toLocaleString('en-AU'),h.plan.slice(5,13).toUpperCase(),h.action,h.actor,h.note].map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</table></div>'
    lucide.createIcons();return
  }
  const controls={
    pending_approval:button('return','undo-2','Return')+(s.valid?button('approve','check','Approve','primary'):''),
    active:button('preview','triangle-alert','Report wagon outage'),
    blocked:button('retry','rotate-cw','Retry replan','primary'),
    rejected:button('new','plus','Create batch','primary')
  }
  const summary={pending_approval:'Human approval required',active:'Approved for simulation',blocked:'Outage unresolved',rejected:'Returned for revision'}
  $('screen').innerHTML=top+'<div class="metrics">'+metric('train-front','Wagons',s.wagons.length)+metric('disc-3','Steel coils',count)+
    metric('weight','Total payload',weight+' <em>t</em>')+metric('gauge','Weight utilisation',(100*weight/max).toFixed(1)+'<em>%</em>')+'</div>'+
    '<div class="box"><div class="pad row"><h2>Wagon layout</h2><span class="pill '+(s.valid?'':'wait')+'">'+icon(s.valid?'shield-check':'triangle-alert')+(s.valid?'Validation passed':'Validation blocked')+'</span></div>'+
    '<div class="train">'+s.wagons.map((x,i)=>'<button data-car="'+i+'" class="car '+(i===selected?'active':'')+'" aria-pressed="'+(i===selected)+'">'+esc(x.wagon_id)+'<canvas></canvas><span>'+x.current_weight_tonne+' / '+x.max_weight_tonne+' t</span></button>').join('')+'</div>'+
    '<div class="detail"><b>'+w.wagon_id+'</b>'+w.products.map(p=>'<span>'+esc(p.material_no)+' · '+p.gross_weight_tonne+' t</span>').join('')+button('detail','scan','Inspect wagon')+'</div></div>'+
    '<div class="grid"><section class="box"><div class="row pad"><h2>Strategy comparison</h2><span class="muted">'+rows.length+' candidates</span></div><div class="scroll"><table><tr><th>Strategy</th><th>Wagons</th><th>Balance</th><th>Safety</th><th>Score</th></tr>'+
    [...rows].sort((a,b)=>b.final_score-a.final_score).map(r=>'<tr class="'+(r.candidate===choice?'winner':'')+'"><td>'+agent(r.candidate)+(r.candidate===choice?' '+icon('badge-check'):'')+'</td><td>'+(r.wagon_count??'-')+'</td><td>'+r.balance_score.toFixed(3)+'</td><td>'+(r.safety_pass&&!r.safety_veto?'Pass':'Veto')+'</td><td><span class="score"><i style="width:'+100*r.final_score+'%"></i></span>'+r.final_score.toFixed(4)+'</td></tr>').join('')+
    '</table></div><div class="detail">'+button('scores','chart-no-axes-column','Score breakdown')+'</div></section>'+
    '<aside class="box"><div class="pad"><div class="label">COUNCIL RECOMMENDATION</div><h2>'+agent(choice)+'</h2><p>'+esc(s.decision.reason.replace(choice,agent(choice)))+'</p></div>'+
    '<div class="pad"><b>'+summary[s.status]+'</b><p>'+esc(s.history[0].actor)+' · '+esc(s.history[0].note)+'</p><div class="actions">'+controls[s.status]+'</div></div></aside></div>'+
    (s.impact?'<div class="box pad"><h2>Change impact</h2><p>Out of service: '+s.disabled.join(', ')+' · Affected: '+s.impact.event.affected_product_ids.join(', ')+'</p><p>Previously unaffected: '+s.impact.preserve.join(', ')+'</p>'+
    (s.blocked?'':'<p>Unchanged cargo sets: '+(retained.join(', ')||'None')+'</p><p>Reassigned: '+s.wagons.flatMap(x=>x.products.filter(p=>s.impact.event.affected_product_ids.includes(p.material_no)).map(p=>p.material_no+' → '+x.wagon_id)).join(', ')+'</p>')+'</div>':'')
  document.querySelectorAll('canvas').forEach((c,i)=>draw(c,s.wagons[i]))
  lucide.createIcons()
}
function modal(title,html,label,op){
  $('title').textContent=title;$('fields').innerHTML=html;$('problem').textContent=''
  $('submit').textContent=label;pending=op;dialog.showModal()
}
async function run(op,payload={}){
  if(busy)return
  busy=true;$('error').textContent='';$('health').textContent='Processing...';$('submit').disabled=true
  try{
    const result=await request(op==='refresh'?null:{action:op,...payload})
    if(op==='preview'){
      modal('Confirm wagon outage','<p>'+payload.wagon+' will be excluded from planning.</p><p>Reassign: '+result.event.affected_product_ids.join(', ')+'</p><p>Potentially preserved: '+(result.preserve.join(', ')||'None')+'</p><p>Full replanning may move other coils. The replacement requires approval.</p>'+reviewer,'Disable and replan','disable')
    }else{
      selected=result.id===state?.id?selected:0
      state=result;dialog.close();render()
    }
    $('health').className='live';$('health').textContent='Backend online'
  }catch(e){
    $('health').className='';$('health').textContent='Check status'
    $(dialog.open?'problem':'error').textContent=e.message+' '
    if(!dialog.open){const retry=document.createElement('button');retry.textContent='Refresh';retry.onclick=()=>run('refresh');$('error').append(retry)}
  }finally{busy=false;$('submit').disabled=false}
}
const reviewer='<label>Reviewer<input required maxlength="60" name="actor" value="Kai Wu"></label>'
$('screen').onclick=e=>{
  if(busy)return
  const btn=e.target.closest('button');if(!btn)return
  const s=state,op=btn.dataset.op
  if(btn.dataset.car!=null){const x=btn.parentElement.scrollLeft;selected=Number(btn.dataset.car);render();document.querySelector('.train').scrollLeft=x;return}
  const w=s?.wagons[selected]
  if(op==='refresh')run(op)
  if(op==='new')modal('New demo batch','<p>Start a separate plan. The current review will leave this workspace; its history is retained.</p><label>Steel coils (8–32)<input type="number" name="count" required min="8" max="32" value="20"></label>','Generate plan',op)
  if(op==='approve'||op==='return')modal(op==='approve'?'Approve loading plan':'Return for revision','<p>'+agent(s.decision.selected_candidate)+' · Version '+s.version+'</p>'+reviewer+'<label>Review notes<textarea maxlength="400" name="note" '+(op==='return'?'required':'')+'></textarea></label>',op==='approve'?'Confirm approval':'Confirm return',op)
  if(op==='preview')run(op,{wagon:w.wagon_id,actor:'Preview'})
  if(op==='retry')run(op,{actor:'Operator'})
  if(op==='detail')modal(w.wagon_id+' · '+w.destination,'<p>Placement coordinates in millimetres</p><table><tr><th>Coil</th><th>Weight</th><th>X</th><th>Y</th></tr>'+w.products.map(p=>'<tr><td>'+p.material_no+'</td><td>'+p.gross_weight_tonne+' t</td><td>'+p.x+'</td><td>'+p.y+'</td></tr>').join('')+'</table>','Close')
  if(op==='scores')modal('Score breakdown',s.candidates.map(r=>'<p><b>'+agent(r.candidate)+'</b> · '+r.final_score.toFixed(4)+'</p><p>'+['efficiency','balance','operations','time'].map(k=>k+' '+r[k+'_score'].toFixed(3)).join(' · ')+'</p>').join('')+'<p>Weights: efficiency 30%, balance 25%, operations 20%, time 15%, safety 10%. A safety veto excludes the candidate.</p>','Close')
}
$('form').onsubmit=e=>{
  e.preventDefault();if(!pending)return dialog.close()
  const data=Object.fromEntries(new FormData(e.target))
  if(data.count)data.count=Number(data.count)
  if(pending==='disable')data.wagon=state.wagons[selected].wagon_id
  run(pending,data)
}
$('close').onclick=()=>dialog.close()
$('overview').onclick=()=>{log=false;if(state)render()}
$('history').onclick=()=>{log=true;if(state)render()}
run('refresh')
