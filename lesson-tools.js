const lessonData = JSON.parse(document.getElementById('lesson-data').textContent);
const deck = lessonData.flashcards;
let cardIndex = 0;
const element = id => document.getElementById(id);
function displayCard() {
  element('card-count').textContent = `Card ${cardIndex + 1} of ${deck.length}`;
  element('card-question').textContent = deck[cardIndex][0];
  element('card-answer').textContent = deck[cardIndex][1];
  element('card-answer').hidden = true;
  element('reveal-answer').textContent = 'Reveal Answer';
  element('reveal-answer').setAttribute('aria-expanded', 'false');
  element('previous-card').disabled = cardIndex === 0;
  element('next-card').disabled = cardIndex === deck.length - 1;
  element('card-dots').replaceChildren(...deck.map((_, i) => {
    const dot = document.createElement('span');
    dot.className = `dot${i === cardIndex ? ' active' : ''}`;
    return dot;
  }));
}
element('reveal-answer').addEventListener('click', () => {
  const answer = element('card-answer');
  answer.hidden = !answer.hidden;
  element('reveal-answer').setAttribute('aria-expanded', String(!answer.hidden));
  element('reveal-answer').textContent = answer.hidden ? 'Reveal Answer' : 'Hide Answer';
});
element('previous-card').addEventListener('click', () => {
  if (cardIndex > 0) { cardIndex--; displayCard(); }
});
element('next-card').addEventListener('click', () => {
  if (cardIndex < deck.length - 1) { cardIndex++; displayCard(); }
});
element('restart-deck').addEventListener('click', () => {
  cardIndex = 0; displayCard(); element('reveal-answer').focus();
});
const quizForm = element('knowledge-check');
function clearResults() {
  element('quiz-result').textContent = '';
  document.querySelectorAll('.quiz-feedback').forEach(feedback => { feedback.hidden = true; });
}
quizForm.addEventListener('change', clearResults);
quizForm.addEventListener('submit', event => {
  event.preventDefault();
  const selections = lessonData.questions.map((_, i) => quizForm.querySelector(`input[name="q${i}"]:checked`));
  const missing = selections.findIndex(value => !value);
  if (missing !== -1) {
    element('quiz-result').textContent = 'Answer all 10 questions before submitting. Your answers have been kept.';
    quizForm.querySelector(`input[name="q${missing}"]`).focus();
    return;
  }
  let score = 0;
  lessonData.questions.forEach((question, i) => {
    const correct = Number(selections[i].value) === question.correct;
    if (correct) score++;
    const feedback = element(`feedback-${i}`);
    feedback.className = 'quiz-feedback ' + (correct ? 'correct' : 'incorrect');
    feedback.textContent = (correct ? 'Correct. ' : 'Review this answer. ') + 'Best answer: ' +
      String.fromCharCode(65 + question.correct) + '. ' + question.explanation;
    feedback.hidden = false;
  });
  element('quiz-result').textContent = `You answered ${score} of ${lessonData.questions.length} correctly (${score * 10}%). Review the explanations below.`;
  element('quiz-result').focus();
});
element('restart-quiz').addEventListener('click', () => {
  quizForm.reset(); clearResults(); quizForm.querySelector('input').focus();
});
displayCard();
