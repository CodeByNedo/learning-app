const personalTasks={items:[],loaded:false,loading:false,draft:'',showDone:false,saving:false};
function homePersonalTasksHTML(){
 const pending=personalTasks.items.filter(task=>!task.completed),done=personalTasks.items.filter(task=>task.completed);
 const row=task=>`<label class="personal-task ${task.completed?'completed':''}"><input type="checkbox" data-personal-task="${task.id}" ${task.completed?'checked':''}><span>${escapeHtml(task.body)}</span></label>`;
 return `<section class="personal-tasks"><div class="continuation-heading"><div><span class="continuation-todo-badge">TODO</span><h3>${t('My tasks')}</h3></div><span class="continuation-count">${pending.length}</span></div><form id="personal-task-form"><input id="personal-task-input" maxlength="1000" required placeholder="${t('Add a task…')}" aria-label="${t('Add a task…')}" value="${escapeHtml(personalTasks.draft)}"><button ${personalTasks.saving?'disabled':''}>+ ${t('Add')}</button></form><p id="personal-task-error" role="alert"></p><div id="personal-task-list">${personalTasks.loaded?(pending.map(row).join('')||`<p class="personal-task-empty">${t('No open tasks. Add anything you want to remember.')}</p>`):`<p class="muted">${t('Loading…')}</p>`}</div>${done.length?`<details id="personal-completed" ${personalTasks.showDone?'open':''}><summary>${t('Completed tasks')} · ${done.length}</summary>${done.map(row).join('')}</details>`:''}</section>`;
}
async function loadPersonalTasks(){
 if(personalTasks.loading)return;personalTasks.loading=true;
 try{const result=await api('home-tasks');personalTasks.items=result.tasks;personalTasks.loaded=true;if(currentPage()==='home')renderHome();}
 catch(error){if($('#personal-task-error'))$('#personal-task-error').textContent=error.message;}
 finally{personalTasks.loading=false;}
}
function bindHomePersonalTasks(){
 if(!personalTasks.loaded&&!personalTasks.loading)loadPersonalTasks();
 const input=$('#personal-task-input');if(!input)return;
 input.oninput=()=>personalTasks.draft=input.value;
 const completed=$('#personal-completed');if(completed)completed.ontoggle=()=>personalTasks.showDone=completed.open;
 $('#personal-task-form').onsubmit=async event=>{
  event.preventDefault();if(personalTasks.saving)return;
  const body=input.value.trim();if(!body)return;personalTasks.saving=true;event.target.querySelector('button').disabled=true;
  try{const result=await api('home-tasks','POST',{body});personalTasks.items.unshift(result.task);personalTasks.draft='';renderHome();$('#personal-task-input')?.focus();}
  catch(error){if($('#personal-task-error'))$('#personal-task-error').textContent=error.message;}
  finally{personalTasks.saving=false;const button=$('#personal-task-form button');if(button)button.disabled=false;}
 };
 document.querySelectorAll('[data-personal-task]').forEach(checkbox=>checkbox.onchange=async()=>{
  const id=Number(checkbox.dataset.personalTask),done=checkbox.checked;checkbox.disabled=true;
  try{const result=await api('home-tasks/'+id,'PATCH',{completed:done});personalTasks.items=personalTasks.items.map(task=>task.id===id?result.task:task);if(currentPage()==='home')renderHome();}
  catch(error){checkbox.checked=!done;checkbox.disabled=false;if($('#personal-task-error'))$('#personal-task-error').textContent=error.message;}
 });
}
