function noteFormattingToolbar(){return `<div class="note-format-tools" role="group" aria-label="${t('Text formatting')}"><button type="button" data-note-format="heading" title="${t('Heading')}">H</button><button type="button" data-note-format="bold" title="${t('Bold')} · Ctrl+B"><b>B</b></button><button type="button" data-note-format="italic" title="${t('Italic')} · Ctrl+I"><i>I</i></button><button type="button" data-note-format="bullet">• ${t('List')}</button><button type="button" data-note-format="number">1. ${t('List')}</button><button type="button" data-note-format="clean">${t('Clean spacing')}</button><button type="button" id="note-preview-toggle">${t('Preview')}</button></div>`;}
function cleanNoteSpacing(text){return text.replace(/\r\n?/g,'\n').replace(/\u00a0/g,' ').replace(/[ \t]+$/gm,'').replace(/\n{3,}/g,'\n\n');}
function formatNoteSelection(text,start,end,action){
 if(action==='clean')return {text:cleanNoteSpacing(text),start:0,end:cleanNoteSpacing(text).length};
 if(action==='bold'||action==='italic'){const marker=action==='bold'?'**':'*',selected=text.slice(start,end)||'…';return {text:text.slice(0,start)+marker+selected+marker+text.slice(end),start:start+marker.length,end:start+marker.length+selected.length};}
 const first=text.lastIndexOf('\n',start-1)+1;
 const boundary=end>start&&text[end-1]==='\n'?end-1:end;
 let last=text.indexOf('\n',boundary);if(last<0)last=text.length;
 const block=text.slice(first,last).split('\n').map((line,index)=>{
  const plain=line.replace(/^\s*(?:#{1,3}\s+|[-*]\s+|\d+\.\s+)/,'');
  return (action==='heading'?'## ':action==='number'?`${index+1}. `:'- ')+plain;
 }).join('\n');
 return {text:text.slice(0,first)+block+text.slice(last),start:first,end:first+block.length};
}
function renderFormattedNote(text){
 const inline=value=>escapeHtml(value).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>').replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g,'$1<em>$2</em>');
 let html='',list=null;
 const close=()=>{if(list){html+=`</${list}>`;list=null;}};
 for(const line of text.split('\n')){
  const heading=line.match(/^(#{1,3})\s+(.+)$/),bullet=line.match(/^\s*[-*]\s+(.+)$/),number=line.match(/^\s*\d+\.\s+(.+)$/);
  if(bullet||number){const kind=bullet?'ul':'ol';if(list!==kind){close();html+=`<${kind}>`;list=kind;}html+=`<li>${inline((bullet||number)[1])}</li>`;}
  else{close();html+=heading?`<h${heading[1].length+1}>${inline(heading[2])}</h${heading[1].length+1}>`:line.trim()?`<p>${inline(line)}</p>`:'<br>';}
 }
 close();return html;
}
function bindNoteUndo(input){
 const snapshot=()=>({text:input.value,start:input.selectionStart,end:input.selectionEnd});
 let current=snapshot(),undo=[],redo=[],restoring=false,lastType='',lastAt=0;
 const capture=()=>{current={...current,start:input.selectionStart,end:input.selectionEnd};};
 const restore=value=>{restoring=true;input.value=value.text;input.focus();input.setSelectionRange(value.start,value.end);input.dispatchEvent(new Event('input',{bubbles:true}));restoring=false;lastType='';lastAt=0;};
 input.addEventListener('beforeinput',capture);
 input.addEventListener('input',event=>{
  if(restoring)return;
  const next=snapshot();if(next.text===current.text)return;
  const type=event.inputType||'',now=Date.now();
  const grouped=['insertText','deleteContentBackward','deleteContentForward'].includes(type)&&type===lastType&&now-lastAt<700&&input.dataset.historyBoundary!=='1';
  if(!grouped){undo.push(current);if(undo.length>100)undo.shift();}
  redo=[];current=next;lastType=type;lastAt=now;delete input.dataset.historyBoundary;
 });
 for(const name of ['pointerdown','blur'])input.addEventListener(name,()=>{lastType='';});
 input.addEventListener('keydown',event=>{
  const key=event.key.toLowerCase();
  if((event.ctrlKey||event.metaKey)&&!event.altKey&&(key==='z'||key==='y')){
   event.preventDefault();event.stopPropagation();
   const backwards=key==='z'&&!event.shiftKey,from=backwards?undo:redo,to=backwards?redo:undo;
   if(!from.length)return;to.push(snapshot());current=from.pop();restore(current);
  }else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End','PageUp','PageDown'].includes(event.key)){lastType='';}
 });
 // Formatting/paste use programmatic edits, so capture their selection explicitly.
 return ()=>{capture();lastType='';input.dataset.historyBoundary='1';};
}
function bindNoteFormatting(){
 const input=$('#note-body'),preview=$('#note-formatted-preview'),toggle=$('#note-preview-toggle');
 const beforeEdit=bindNoteUndo(input);
 document.querySelectorAll('[data-note-format]').forEach(button=>button.onclick=()=>{
  const result=formatNoteSelection(input.value,input.selectionStart,input.selectionEnd,button.dataset.noteFormat);
  if(result.text.length>input.maxLength){toast(t('Note text must be at most 100000 characters.'));return;}
  beforeEdit();input.value=result.text;input.hidden=false;preview.hidden=true;toggle.textContent=t('Preview');input.focus();input.setSelectionRange(result.start,result.end);input.dispatchEvent(new Event('input',{bubbles:true}));
 });
 toggle.onclick=()=>{const showing=preview.hidden;preview.hidden=!showing;input.hidden=showing;toggle.textContent=t(showing?'Edit':'Preview');if(showing)preview.innerHTML=renderFormattedNote(input.value);};
 input.addEventListener('paste',event=>{const text=event.clipboardData?.getData('text/plain');if(!text)return;event.preventDefault();beforeEdit();const clean=cleanNoteSpacing(text);const available=input.maxLength-input.value.length+(input.selectionEnd-input.selectionStart);input.setRangeText(clean.slice(0,Math.max(0,available)),input.selectionStart,input.selectionEnd,'end');input.dispatchEvent(new Event('input',{bubbles:true}));});
 input.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&!event.altKey&&!event.shiftKey&&['b','i'].includes(event.key.toLowerCase())){event.preventDefault();document.querySelector(`[data-note-format="${event.key.toLowerCase()==='b'?'bold':'italic'}"]`).click();}});
}

// Keep editing shortcuts scoped to the frontmost notebook dialog.
document.addEventListener('keydown',event=>{
 const dialog=document.querySelector('#notes-dialog');
 if(!dialog?.open||event.defaultPrevented||event.isComposing||event.altKey||!(event.ctrlKey||event.metaKey))return;
 const top=[...document.querySelectorAll('dialog[open]')].at(-1);
 if(top!==dialog)return;
 const key=event.key.toLowerCase();
 if((key==='s'&&!event.shiftKey)||(key==='enter'&&!event.shiftKey)){
  event.preventDefault();const form=document.querySelector('#note-form'),save=document.querySelector('#save-note');
  if(form&&save&&!save.disabled&&!notebook.saving)form.requestSubmit(save);
 }else if(key==='f'&&!event.shiftKey){
  event.preventDefault();const search=document.querySelector('#note-search');search?.focus();search?.select();
 }else if(key==='p'&&event.shiftKey){
  event.preventDefault();document.querySelector('#note-preview-toggle')?.click();
 }
});
