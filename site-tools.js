document.querySelectorAll('[data-print]').forEach(b=>b.addEventListener('click',()=>window.print()));
// Progress contains only lesson filenames, never personal or care information.
const progressBox=document.querySelector('[data-progress]');
if(progressBox){
 const key='ready2care-reviewed-v1';let reviewed=[];
 try{const value=JSON.parse(localStorage.getItem(key)||'[]');if(Array.isArray(value))reviewed=value.filter(v=>typeof v==='string');}catch{}
 progressBox.checked=reviewed.includes(progressBox.dataset.progress);
 progressBox.addEventListener('change',()=>{reviewed=reviewed.filter(v=>v!==progressBox.dataset.progress);if(progressBox.checked)reviewed.push(progressBox.dataset.progress);try{localStorage.setItem(key,JSON.stringify(reviewed));document.getElementById('progress-status').textContent='Review progress saved in this browser. It is not a training certificate.';}catch{document.getElementById('progress-status').textContent='This browser could not save progress. Use your planner to record it.';}});
}
