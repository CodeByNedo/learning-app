const personalTasks={draft:'',showDone:false,saving:false,editing:null,editText:''};
function boardTaskHTML(task){
 if(personalTasks.editing===task.id)return `<div class="board-task board-task-edit"><textarea data-task-edit-input="${task.id}" maxlength="10000" rows="2" aria-label="${t('Edit')}">${escapeHtml(personalTasks.editText)}</textarea><div><button type="button" data-task-save="${task.id}">${t('Save')}</button><button type="button" data-task-cancel>${t('Cancel')}</button></div></div>`;
 const subject=state.subjects.find(s=>s.id===task.subject_id);
 const code=subject?.abbreviation||subject?.name.split(/\s+/).filter(Boolean).slice(0,3).map(word=>word[0]).join('').toUpperCase();
 return `<div data-board-task="${task.id}" class="board-task ${subject?'board-task-study':''} ${task.completed?'completed':''}"><input type="checkbox" aria-label="${escapeHtml(task.body)}" data-personal-task="${task.id}" ${task.completed?'checked':''}><span class="board-task-content">${subject?`<span class="board-task-origin">${t('After studying')}</span><span class="board-subject-tag" title="${escapeHtml(subject.name)}">${escapeHtml(code)}</span>`:''}<span>${escapeHtml(task.body)}</span></span><button type="button" class="board-edit" data-task-edit="${task.id}" title="${t('Edit')}" aria-label="${t('Edit')}: ${escapeHtml(task.body)}">✎</button></div>`;
}
function homePersonalTasksHTML(){
 const tasks=state.board_tasks||[],pending=tasks.filter(task=>!task.completed),done=tasks.filter(task=>task.completed);
 return `<section class="chalkboard" aria-label="${t('Task board')}"><div class="board-heading"><div><span class="board-eyebrow">TODO</span><h3>${t('For next time')}</h3></div><span class="board-count">${pending.length}</span></div><form id="personal-task-form"><input id="personal-task-input" maxlength="1000" required placeholder="${t('Write on the board…')}" aria-label="${t('Add a task…')}" value="${escapeHtml(personalTasks.draft)}"><button ${personalTasks.saving?'disabled':''}>+ ${t('Add')}</button></form><p id="personal-task-error" role="alert"></p><div class="board-task-list" tabindex="0" role="region" aria-label="${t('Open tasks')}">${pending.map(boardTaskHTML).join('')||`<div class="board-empty"><span aria-hidden="true">✓</span><p>${t('A clean board. Add a task or leave one after studying.')}</p></div>`}</div>${done.length?`<details id="personal-completed" ${personalTasks.showDone?'open':''}><summary>${t('Completed tasks')} · ${done.length}</summary><div class="board-completed-list">${done.map(boardTaskHTML).join('')}</div></details>`:''}<div class="board-ledge"><i aria-hidden="true"></i><i aria-hidden="true"></i><button type="button" class="board-sponge" draggable="true" aria-pressed="false" title="${t('Drag the eraser onto a task')}" aria-label="${t('Drag the eraser onto a task')}"></button></div></section>`;
}
function bindBoardCheckboxes(){
 bindBoardEraser();
 document.querySelectorAll('[data-task-edit]').forEach(button=>button.onclick=event=>{
  event.stopPropagation();const task=(state.board_tasks||[]).find(task=>task.id===Number(button.dataset.taskEdit));
  if(!task)return;personalTasks.editing=task.id;personalTasks.editText=task.body;render();document.querySelector('[data-task-edit-input]')?.focus();
 });
 document.querySelectorAll('[data-task-edit-input]').forEach(input=>{
  input.oninput=()=>personalTasks.editText=input.value;
  input.onkeydown=event=>{if(event.key==='Escape'){personalTasks.editing=null;render();}if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)){event.preventDefault();input.closest('.board-task-edit').querySelector('[data-task-save]').click();}};
 });
 document.querySelectorAll('[data-task-cancel]').forEach(button=>button.onclick=()=>{personalTasks.editing=null;render();});
 document.querySelectorAll('[data-task-save]').forEach(button=>button.onclick=async()=>{
  const body=personalTasks.editText.trim();if(!body)return;button.disabled=true;
  try{await api('home-tasks/'+Number(button.dataset.taskSave),'PATCH',{body});personalTasks.editing=null;await refresh();}
  catch(error){button.disabled=false;toast(error.message);}
 });
 document.querySelectorAll('[data-personal-task]').forEach(checkbox=>checkbox.onchange=async()=>{
  checkbox.disabled=true;const done=checkbox.checked;
  try{await api('home-tasks/'+Number(checkbox.dataset.personalTask),'PATCH',{completed:done});await refresh();}
  catch(error){checkbox.checked=!done;checkbox.disabled=false;toast(error.message);}
 });
}
function bindHomePersonalTasks(){
 const input=$('#personal-task-input');if(!input)return;
 input.oninput=()=>personalTasks.draft=input.value;
 const completed=$('#personal-completed');if(completed)completed.ontoggle=()=>personalTasks.showDone=completed.open;
 $('#personal-task-form').onsubmit=async event=>{
  event.preventDefault();if(personalTasks.saving)return;
  const body=input.value.trim();if(!body)return;personalTasks.saving=true;event.target.querySelector('button').disabled=true;
  try{await api('home-tasks','POST',{body});personalTasks.draft='';await refresh();$('#personal-task-input')?.focus();}
  catch(error){if($('#personal-task-error'))$('#personal-task-error').textContent=error.message;}
  finally{personalTasks.saving=false;const button=$('#personal-task-form button');if(button)button.disabled=false;}
 };
 bindBoardCheckboxes();
}
function studyBoardTasksHTML(subject){
 const tasks=(state.board_tasks||[]).filter(task=>task.subject_id===subject.id&&!task.completed);
 return `<aside class="study-todo study-board"><strong>TODO · ${t('For next time')}</strong><div>${tasks.map(boardTaskHTML).join('')}</div><a class="text-link" href="#home">${t('Task board')} →</a></aside>`;
}

function bindBoardEraser(){
 const board=document.querySelector('.chalkboard');
 if(!board)return;
 const sponge=board.querySelector('.board-sponge');
 if(!sponge)return;
 const mime='application/x-ajde-eraser';
 let armed=false;
 const clear=()=>{
  armed=false;board.classList.remove('board-erasing');sponge.setAttribute('aria-pressed','false');
  board.querySelectorAll('.board-erase-target').forEach(row=>row.classList.remove('board-erase-target'));
 };
 const erase=async row=>{
  clear();
  row.classList.add('board-erasing-task');
  try{await api('home-tasks/'+Number(row.dataset.boardTask),'PATCH',{completed:true});await refresh();}
  catch(error){row.classList.remove('board-erasing-task');toast(error.message);}
 };
 sponge.ondragstart=event=>{
  event.dataTransfer.setData(mime,'eraser');event.dataTransfer.effectAllowed='move';
  board.classList.add('board-erasing');
 };
 sponge.ondragend=clear;
 // Click then choose a task also works without dragging (keyboard/touch).
 sponge.onclick=()=>{armed=!armed;board.classList.toggle('board-erasing',armed);sponge.setAttribute('aria-pressed',String(armed));};
 sponge.onkeydown=event=>{if(event.key==='Escape')clear();};
 board.querySelectorAll('.board-task-list [data-board-task]').forEach(row=>{
  row.ondragover=event=>{
   if(!Array.from(event.dataTransfer.types).includes(mime))return;
   event.preventDefault();event.stopPropagation();event.dataTransfer.dropEffect='move';
   board.querySelectorAll('.board-erase-target').forEach(other=>other.classList.remove('board-erase-target'));
   row.classList.add('board-erase-target');
   const list=row.closest('.board-task-list,.board-completed-list');
   if(list){const bounds=list.getBoundingClientRect();if(event.clientY<bounds.top+35)list.scrollTop-=12;else if(event.clientY>bounds.bottom-35)list.scrollTop+=12;}
  };
  row.ondragleave=event=>{if(!row.contains(event.relatedTarget))row.classList.remove('board-erase-target');};
  row.ondrop=event=>{
   if(event.dataTransfer.getData(mime)!=='eraser')return;
   event.preventDefault();event.stopPropagation();erase(row);
  };
  row.onclick=event=>{if(armed){event.preventDefault();event.stopPropagation();erase(row);}};
 });
 board.onkeydown=event=>{if(event.key==='Escape')clear();};
}
