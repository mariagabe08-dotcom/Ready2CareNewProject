(()=>{
 const form=document.querySelector('[data-draft]');if(!form)return;
 const message=document.getElementById('draft-status');
 const fields=()=>Array.from(form.querySelectorAll('input:not([type=file]),textarea,select')).filter(x=>x.id);
 const values=()=>Object.fromEntries(fields().map(x=>[x.id,x.type==='checkbox'?x.checked:x.value]));
 document.getElementById('save-draft')?.addEventListener('click',()=>{
  const data={version:1,tool:form.dataset.draft,values:values()};const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='Ready2Care-'+form.dataset.draft+'-draft.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);message.textContent='Draft download requested. Keep that file to reopen and edit your work.';
 });
 document.getElementById('open-draft')?.addEventListener('click',()=>document.getElementById('draft-file').click());
 document.getElementById('draft-file')?.addEventListener('change',async event=>{
  try{const file=event.target.files[0];if(!file)return;if(file.size>1000000)throw Error('File is too large.');const data=JSON.parse(await file.text());if(data.version!==1||data.tool!==form.dataset.draft||!data.values||typeof data.values!=='object'||Array.isArray(data.values))throw Error('Choose a matching Ready2Care draft.');const fs=fields();if(fs.some(x=>Object.hasOwn(data.values,x.id)&&(x.type==='checkbox'?typeof data.values[x.id]!=='boolean':typeof data.values[x.id]!=='string'||data.values[x.id].length>20000)))throw Error('The draft has invalid fields.');for(const x of fs){if(!Object.hasOwn(data.values,x.id))continue;if(x.type==='checkbox')x.checked=data.values[x.id];else if(x.tagName!=='SELECT'||Array.from(x.options).some(o=>o.value===data.values[x.id]))x.value=data.values[x.id];x.dispatchEvent(new Event('input',{bubbles:true}));}message.textContent='Draft opened. Review your entries before saving or printing.';}catch(error){message.textContent='Unable to open draft: '+error.message;}finally{event.target.value='';}
 });
})();
