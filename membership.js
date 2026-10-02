(()=>{
 const $=id=>document.getElementById(id);let csrf='';
 function status(text,error=false){const node=$('account-status');if(node){node.textContent=text;node.classList.toggle('error',error);}}
 async function api(path,data){let response;try{response=await fetch(path,{method:data===undefined?'GET':'POST',credentials:'same-origin',headers:data===undefined?{}:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:data===undefined?undefined:JSON.stringify(data)});}catch{throw Error('Account services are unavailable. Please try again later.');}let payload;try{payload=await response.json();}catch{throw Error('Open this page through the Ready2Care account server.');}if(!response.ok)throw Error(payload.error||'Please try again.');return payload;}
 const screen=document.body.dataset.accountScreen;
 const form=$('account-form');
 const setupToken=screen==='setup'?location.hash.slice(1):'';
 const verificationToken=screen==='verify'?location.hash.slice(1):'';
 if(screen==='verify')history.replaceState(null,'',location.pathname);
 if(screen==='setup')history.replaceState(null,'',location.pathname);
 async function load(){
  try{
   const [me,config]=await Promise.all([api('/api/me'),api('/api/status')]);csrf=me.csrf||'';
   if(screen==='join'){
    $('payment-availability').textContent=config.enrollmentReady?(config.paymentMode==='test'?'Test enrollment: verify your email, then complete test checkout. No real money is charged.':'Create an account, verify your email, then pay $80 once. No recurring subscription.'):'Enrollment is not open yet. Verification email and payment checkout still need to be connected. No payment will be collected.';
    $('account-submit').disabled=!config.enrollmentReady;
    $('account-submit').textContent=config.enrollmentReady?'Create Account & Send Verification Email':'Enrollment Not Open Yet';
    if(me.user){$('existing-account').hidden=false;$('existing-account').textContent='You are signed in. Open My Account to view access or continue checkout.';}
   }
   if(screen==='login'||screen==='admin-login'){
    if(me.user&&((screen==='admin-login'&&me.user.role==='admin')||screen==='login'))location.replace(me.user.role==='admin'?'admin.html':'account.html');
   }
   if(screen==='account'||screen==='admin'){
    if(!me.user){location.replace(screen==='admin'?'admin-login.html':'login.html');return;}
    if(screen==='admin'&&me.user.role!=='admin'){location.replace('account.html');return;}
    $('welcome-name').textContent=me.user.name;
    $('account-email').textContent=me.user.email;
    const paid=me.user.role==='admin'||Boolean(me.user.paid);
    $('access-description').textContent=me.user.role==='admin'?'Administrator access — you can open all learning and career resources.':paid?'Your Ready2Care membership is active. Your one-time payment has been confirmed.':!me.user.email_verified?'Your account is saved. Verify your email first, then complete the $80 one-time payment.':'Email verified. Continue to the $80 one-time payment to activate membership.';
    if($('verification-actions'))$('verification-actions').hidden=paid||Boolean(me.user.email_verified);
    if($('resend-verification'))$('resend-verification').disabled=!config.emailReady;
    if($('verification-availability'))$('verification-availability').textContent=config.emailReady?'Check your inbox and spam folder. Verification links expire after 24 hours.':'Verification email is not connected yet. No verification message has been sent.';
    if($('study-access'))$('study-access').hidden=!paid;
    if($('checkout-button')){$('checkout-button').hidden=paid;$('checkout-button').disabled=!config.checkoutReady||!me.user.email_verified;}
    if($('checkout-button')&&config.paymentProvider==='square')$('checkout-button').textContent='Pay with Square · $80 One-Time Fee';
    if($('payment-availability'))$('payment-availability').textContent=!paid&&!config.checkoutReady?'Enrollment payments are not available yet. No payment has been taken.':config.paymentMode==='test'&&!paid?'Test checkout is enabled. Test payments do not charge real money.':'';
    if(new URLSearchParams(location.search).get('payment')==='processing'&&!paid)status('Payment confirmation is pending. Use Refresh Access after checkout; the payment return page alone does not unlock membership.');
    if(new URLSearchParams(location.search).get('payment')==='canceled'&&!paid)status('Checkout was canceled. Membership is still awaiting payment.');
    if(new URLSearchParams(location.search).get('verification')==='sent'&&!me.user.email_verified)status('Verification email sent. Open the link from your inbox or spam folder to continue.');
    if(new URLSearchParams(location.search).get('verification')==='failed'&&!me.user.email_verified)status('Your account was saved, but the verification email could not be sent. Use Resend verification email to try again. No payment has been taken.',true);
    if(screen==='admin'){
     if($('launch-checks')){const readiness=await api('/api/admin/readiness');const checks=readiness.checks.map(c=>{const li=document.createElement('li');const title=document.createElement('strong');title.textContent=c.label+' — '+c.state;const text=document.createElement('p');text.textContent=c.detail;li.append(title,text);return li;});$('launch-checks').replaceChildren(...checks);}

     $('admin-payment-state').textContent=config.paymentProvider==='square'?'Square selected. Your payment link is saved; automatic membership activation is not connected yet.':config.checkoutReady?(config.paymentMode==='live'?'Live checkout connected — $80 USD, one time.':'Test checkout connected. Real customer payments are not enabled.'):'Checkout is not connected yet. Customer payments are unavailable.';
     if(config.paymentProvider==='square'&&$('square-payment-link')){const settings=await api('/api/admin/payment-settings');$('square-payment-link').href=settings.squarePaymentLink;$('square-payment-link').hidden=false;$('website-domain').textContent=settings.websiteDomain;}
     if($('admin-email-state'))$('admin-email-state').textContent=config.emailReady?'Verification email service configured. Confirm delivery with a real inbox test before opening enrollment.':'Verification email is not connected. New enrollment remains closed.';
     const result=await api('/api/admin/members');$('member-count').textContent=String(result.members.length);$('paid-count').textContent=String(result.members.filter(m=>m.paid).length);const rows=result.members.map(member=>{const tr=document.createElement('tr');[member.name,member.email,member.paid?'Active':member.email_verified?'Awaiting payment':'Awaiting email verification',new Date(member.created*1000).toLocaleDateString()].forEach(text=>{const td=document.createElement('td');td.textContent=text;tr.append(td);});return tr;});$('member-rows').replaceChildren(...rows);$('no-members').hidden=rows.length>0;
    }
   }
   if(screen==='verify'){
    $('verify-button').disabled=!verificationToken;
    if(!verificationToken)status('Open the full link from your verification email. If it has expired, log in and request a new email.',true);
   }
  }catch(error){status(error.message,true);if($('account-submit'))$('account-submit').disabled=true;}
 }
 form?.addEventListener('submit',async event=>{
  event.preventDefault();const button=$('account-submit');button.disabled=true;status('Please wait…');
  try{
   const password=$('password').value;
   if($('password-confirm')&&password!==$('password-confirm').value)throw Error('The passwords do not match.');
   const data={email:$('email').value,password};if($('name'))data.name=$('name').value;
   let endpoint='/api/login';if(screen==='join')endpoint='/api/signup';if(screen==='setup'){endpoint='/api/admin/setup';data.token=setupToken;}
   if(screen==='admin-login')data.admin=true;
   const result=await api(endpoint,data);csrf=result.csrf;
   if(screen==='join'){
    location.assign('account.html?verification='+(result.verificationSent?'sent':'failed'));
   }else location.assign(result.user.role==='admin'?'admin.html':'account.html');
  }catch(error){status(error.message,true);button.disabled=false;}
 });
 $('logout-button')?.addEventListener('click',async()=>{try{await api('/api/logout',{});location.assign('login.html');}catch(error){status(error.message,true);}});
 $('refresh-access')?.addEventListener('click',load);
 $('resend-verification')?.addEventListener('click',async()=>{const button=$('resend-verification');button.disabled=true;try{await api('/api/resend-verification',{});status('Verification email sent. Check your inbox and spam folder.');}catch(error){status(error.message,true);}finally{button.disabled=false;}});
 $('verify-button')?.addEventListener('click',async()=>{const button=$('verify-button');button.disabled=true;try{const verified=await api('/api/verify-email',{token:verificationToken});status('Your email is verified. Continuing to your account…');const me=await api('/api/me');csrf=me.csrf||'';if(verified.accountMatched&&me.user?.email_verified){const config=await api('/api/status');if(config.checkoutReady&&!me.user.paid&&me.user.role!=='admin'){const checkout=await api('/api/checkout',{});location.assign(checkout.url);return;}location.assign('account.html');}else location.assign('login.html');}catch(error){status(error.message,true);button.disabled=false;}});
 $('checkout-button')?.addEventListener('click',async()=>{const button=$('checkout-button');button.disabled=true;try{const result=await api('/api/checkout',{});if(result.alreadyMember)await load();else location.assign(result.url);}catch(error){status(error.message,true);button.disabled=false;}});
 $('password-form')?.addEventListener('submit',async event=>{event.preventDefault();try{const result=await api('/api/password',{currentPassword:$('current-password').value,password:$('new-password').value});csrf=result.csrf;event.target.reset();status('Your password was changed. Other signed-in sessions were ended.');}catch(error){status(error.message,true);}});
 load();
})();
