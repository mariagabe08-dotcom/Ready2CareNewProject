const positionChoices = [
  ['CNA', 'Certified Nursing Assistant (CNA / NAC)'],
  ['HCA', 'Home Care Aide (HCA)'],
  ['LPN', 'Licensed Practical Nurse (LPN)'],
  ['RN', 'Registered Nurse (RN)'],
  ['Caregiver', 'Caregiver / Personal Care Assistant'],
  ['CNA student', 'CNA Student / Trainee'],
  ['HCA student', 'HCA Student / Trainee'],
  ['Medical Assistant', 'Medical Assistant'],
  ['Patient Care Technician', 'Patient Care Technician'],
  ['Other', 'Other care position']
];
const commonSkills = ['Respectful communication', 'Active listening', 'Teamwork', 'Dependability', 'Time management', 'Professional boundaries', 'Confidentiality', 'Attention to detail', 'Following assigned care plans', 'Observation and reporting', 'Accurate documentation', 'Person-centered care', 'Supporting independence', 'Cultural sensitivity', 'Responding to feedback', 'Organizing daily tasks'];
const roleSkills = {
  CNA: ['Assistance with activities of daily living', 'Bathing and grooming assistance', 'Dressing assistance', 'Oral care', 'Toileting assistance', 'Vital signs measurement', 'Positioning and mobility assistance', 'Transfer assistance', 'Meal and hydration assistance', 'Hand hygiene', 'Infection prevention practices', 'Respecting resident rights'],
  HCA: ['Assistance with activities of daily living', 'Personal care assistance', 'Supporting client choices', 'Following service plans', 'Meal planning and preparation', 'Food safety', 'Household task support', 'Home safety awareness', 'Mobility assistance', 'Hand hygiene', 'Infection prevention practices', 'Recognizing changes from baseline'],
  LPN: ['Nursing care under appropriate direction', 'Patient observation and reporting', 'Medication administration within authorized scope', 'Monitoring treatment responses', 'Nursing documentation', 'Contributing to care planning', 'Infection prevention practices', 'Patient teaching within authorized scope'],
  RN: ['Nursing assessment', 'Care planning', 'Medication administration within authorized scope', 'Evaluating patient responses', 'Patient education', 'Nursing documentation', 'Care coordination', 'Infection prevention practices'],
  Caregiver: ['Companionship', 'Supporting daily routines', 'Meal preparation', 'Household task support', 'Supporting independence', 'Home safety awareness']
};
function pickerRole() {
  const entered = field('role');
  const found = positionChoices.find(([key,label]) => entered === label || entered === key);
  return found ? found[0] : '';
}
function skillGroup() {
  const role = pickerRole();
  return role === 'CNA student' ? 'CNA' : role === 'HCA student' ? 'HCA' : role;
}
function selectedSkills() {
  return field('skills').split('\n').map(value => value.trim()).filter(Boolean);
}
function applyField(key, value, message) {
  drafts[mode].values[key] = value;
  const input = document.getElementById('field-' + key);
  if (input) input.value = value;
  render();
  $('status').textContent = message || 'Text added. Review it, edit it if needed, and save your draft.';
}
function addText(key, text) {
  const current = field(key).trim();
  if (current.includes(text)) {
    $('status').textContent = 'That wording is already in your document.';
    return;
  }
  applyField(key, current ? current + '\n\n' + text : text);
}
function displayWritingHelp() {
  $('position-choice').value = pickerRole();
  const list = [...new Set([...commonSkills, ...(roleSkills[skillGroup()] || [])])];
  const selected = selectedSkills();
  $('skill-choices').innerHTML = list.map((skill, index) => '<label class="skill-choice"><input type="checkbox" data-skill="'+escape(skill)+'" '+(selected.includes(skill)?'checked':'')+'><span>'+escape(skill)+'</span></label>').join('');
  $('skill-choices').querySelectorAll('[data-skill]').forEach(checkbox => checkbox.addEventListener('change', () => {
    const name = checkbox.dataset.skill;
    let skills = selectedSkills();
    if (checkbox.checked && !skills.includes(name)) skills.push(name);
    if (!checkbox.checked) skills = skills.filter(skill => skill !== name);
    applyField('skills', skills.join('\n'), checkbox.checked ? 'Skill added. Choose only skills you have actually learned and can demonstrate.' : 'Skill removed.');
  }));
  $('skills-help-label').textContent = mode === 'resume' ? 'Click to add resume skills' : 'Click to add skills to your cover letter';
  const position = field('role') || 'care';
  const starters = mode === 'resume' ? [
    ['summary','Add a simple professional summary','Motivated candidate seeking a '+position+' position, with a commitment to respectful care, clear communication, and dependable teamwork.'],
    ['summary','Add a student / new graduate summary','Candidate preparing to begin a career in care. Committed to applying course learning, asking for guidance, and supporting people with dignity and respect.'],
    ['summary','Add a returning-to-work summary','Candidate returning to the care workforce, with a focus on reliability, respectful communication, and continued learning.'],
    ['experience','Add a communication experience bullet','Communicated respectfully with people receiving care and shared relevant information with the appropriate team members.'],
    ['experience','Add a teamwork experience bullet','Worked with team members to organize assigned responsibilities and communicated when support or clarification was needed.'],
    ['experience','Add a person-centered care bullet','Supported individual preferences and protected dignity and privacy during assigned care.']
  ] : [
    ['greeting','Add a greeting','Dear Hiring Manager,'],
    ['opening','Add an opening paragraph','I am applying for the '+position+' position with your team. I am interested in contributing to respectful, person-centered care and learning more about your organization.'],
    ['body','Add a teamwork paragraph','I value clear communication, dependable teamwork, and feedback that helps me improve. I would welcome the opportunity to discuss how my background matches the needs of your team.'],
    ['body','Add a new-to-care paragraph','As I begin my career in care, I am committed to learning, following appropriate guidance, and treating each person with dignity and respect.'],
    ['closing','Add a closing paragraph','Thank you for considering my application. I would welcome an opportunity to discuss my qualifications and interest in the position.'],
    ['signoff','Add a sign-off','Sincerely,']
  ];
  $('wording-choices').innerHTML = starters.map(([key,label,text], index) => '<button type="button" data-starter="'+index+'">'+label+'</button>').join('');
  $('wording-choices').querySelectorAll('[data-starter]').forEach(button => button.addEventListener('click', () => {
    const [key,label,text] = starters[Number(button.dataset.starter)];
    addText(key,text);
  }));
}
$('position-choice').innerHTML = '<option value="">Choose a position</option>' + positionChoices.map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('');
$('position-choice').addEventListener('change', () => {
  const found = positionChoices.find(([key]) => key === $('position-choice').value);
  if (!found) return;
  applyField('role', found[1], 'Target position added. Selecting a position does not add a credential or certification.');
  if (mode === 'letter' && (!field('subject') || field('subject').startsWith('Application for '))) {
    applyField('subject', 'Application for ' + found[1]);
  }
  displayWritingHelp();
});
const originalShowEditor = showEditor;
showEditor = function() { originalShowEditor(); displayWritingHelp(); };
$('fields').addEventListener('input', event => {
  if (event.target.dataset.key === 'role' || event.target.dataset.key === 'skills') displayWritingHelp();
});
displayWritingHelp();
