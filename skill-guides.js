(()=>{
 const steps=[...document.querySelectorAll('[data-step]')];
 const progress=document.querySelector('.skill-progress');
 function update(){if(progress)progress.textContent=steps.filter(input=>input.checked).length+' of '+steps.length+' study steps reviewed';}
 steps.forEach(input=>input.addEventListener('change',update));
 document.querySelector('[data-reset-steps]')?.addEventListener('click',()=>{steps.forEach(input=>input.checked=false);update();});
 document.querySelector('[data-skill-print]')?.addEventListener('click',()=>window.print());
 const search=document.getElementById('skill-search');
 const cards=[...document.querySelectorAll('[data-skill-card]')];
 search?.addEventListener('input',()=>{const terms=search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);let count=0;cards.forEach(card=>{card.hidden=!terms.every(term=>card.dataset.search.includes(term));if(!card.hidden)count++;});document.getElementById('skill-search-status').textContent=terms.length?(count+' matching skill guides'):'';});
})();
