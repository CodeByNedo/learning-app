const appUpdates={result:null,busy:false,dismissed:false};
function updateSummary(){
 const data=appUpdates.result;
 if(!data)return t('Check for published stable versions.');
 if(data.status!=='ok')return t('Could not check updates. Try again when online.');
 return data.available?`${t('New version available')}: ${escapeHtml(data.available.version)}`:t('You have the latest published version.');
}
function renderUpdateSettings(){
 const host=$('#page-settings .settings-layout');if(!host)return;
 host.insertAdjacentHTML('beforeend',`<section class="panel update-settings"><h2>${t('Application updates')}</h2><p>${t('Version')}: <strong id="update-current">${appUpdates.result?escapeHtml(appUpdates.result.current_version):'…'}</strong></p><p class="muted" id="update-summary">${updateSummary()}</p><button type="button" id="check-app-updates" ${appUpdates.busy?'disabled':''}>${t('Check for updates')}</button>${appUpdates.result?.available?`<a class="button-link secondary" target="_blank" rel="noopener" href="${escapeHtml(appUpdates.result.available.download_url)}">${t('Download update')}</a><p class="muted">${t('Close Ajde before running the installer. Your local data stays saved.')}</p><details><summary>${t('What changed?')}</summary><p class="release-notes">${escapeHtml(appUpdates.result.available.notes)}</p></details>`:''}</section>`);
 $('#check-app-updates').onclick=()=>checkAppUpdates(true);
}
function showUpdateBanner(){
 $('#app-update-banner')?.remove();const release=appUpdates.result?.available;
 if(!release||appUpdates.dismissed)return;
 const header=document.querySelector('.sticky-header');if(!header)return;
 header.insertAdjacentHTML('afterend',`<aside id="app-update-banner" role="status" aria-live="polite"><div class="update-banner-copy"><strong>${t('New version available')} · ${escapeHtml(release.version)}</strong><span>${t('Close Ajde before running the installer. Your local data stays saved.')}</span></div><a class="button-link" href="${escapeHtml(release.download_url)}" target="_blank" rel="noopener">${t('Download update')}</a><button type="button" class="secondary" id="dismiss-app-update">${t('Later')}</button><details class="update-banner-notes"><summary>${t('What changed?')}</summary><p class="release-notes">${escapeHtml(release.notes)}</p></details></aside>`);
 $('#dismiss-app-update').onclick=()=>{appUpdates.dismissed=true;$('#app-update-banner').remove();};
}
async function checkAppUpdates(manual=false){
 if(appUpdates.busy)return;appUpdates.busy=true;
 if($('#check-app-updates'))$('#check-app-updates').disabled=true;
 try{appUpdates.result=await api('updates');if(manual)appUpdates.dismissed=false;showUpdateBanner();}
 catch{appUpdates.result={status:'unavailable',current_version:appUpdates.result?.current_version||'—',available:null};}
 finally{appUpdates.busy=false;if(typeof currentPage==='function'&&currentPage()==='settings'){$('#page-settings .update-settings')?.remove();renderUpdateSettings();}}
}
setTimeout(()=>checkAppUpdates(),1500);

setInterval(()=>checkAppUpdates(),30*60*1000);
