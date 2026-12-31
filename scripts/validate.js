const fs = require("node:fs");
const vm = require("node:vm");

const app = fs.readFileSync("assets/app.js", "utf8");
const html = fs.readFileSync("index.html", "utf8");
const css = fs.readFileSync("assets/style.css", "utf8");
const readme = fs.readFileSync("README.md", "utf8");

new Function(app);

const domMarker = "const $=id=>document.getElementById(id);";
const bankEnd = app.indexOf(domMarker);
if (bankEnd < 0) throw new Error("Não foi possível localizar o início da interface no app.js.");

const context = {};
vm.runInNewContext(
  app.slice(0, bankEnd) +
    "\nglobalThis.__bank = bank; globalThis.__isOfficialQuestion = isOfficialQuestion;",
  context
);

const bank = context.__bank;
const isOfficialQuestion = context.__isOfficialQuestion;
if (!Array.isArray(bank)) throw new Error("Banco de questões não foi carregado.");

const counts = {};
const officialCounts = {};
const prompts = new Set();
const duplicatePrompts = [];
const invalidQuestions = [];

for (const q of bank) {
  counts[q.subject] = (counts[q.subject] || 0) + 1;
  if (isOfficialQuestion(q)) {
    officialCounts[q.subject] = (officialCounts[q.subject] || 0) + 1;
  }

  if (
    !q.subject ||
    !q.topic ||
    typeof q.text !== "string" ||
    !Array.isArray(q.opts) ||
    q.opts.length !== 5 ||
    new Set(q.opts).size !== 5 ||
    !Number.isInteger(q.answer) ||
    q.answer < 0 ||
    q.answer >= 5 ||
    typeof q.why !== "string" ||
    !q.why.trim()
  ) {
    invalidQuestions.push(q.text || "(questão sem enunciado)");
  }

  const key = q.text.trim().toLocaleLowerCase("pt-BR");
  if (prompts.has(key)) duplicatePrompts.push(q.text);
  prompts.add(key);
}

if (invalidQuestions.length) {
  throw new Error("Questões com alternativas/gabarito/justificativa inválidos: " + invalidQuestions.length);
}
if (duplicatePrompts.length) {
  throw new Error("Enunciados duplicados: " + duplicatePrompts.join(" | "));
}
const mathEquationKeys = bank
  .filter(q => q.subject === "Matemática")
  .map(q => (q.text.match(/\d+\s*x\s*[-+−]\s*\d+\s*=\s*\d+/i) || [])[0])
  .filter(Boolean)
  .map(value => value.replace(/\s+/g, "").replace("−", "-"));
if (new Set(mathEquationKeys).size !== mathEquationKeys.length) {
  throw new Error("Há exercícios de equação do 1º grau repetidos no banco.");
}
const complementaryTopics = new Set(["Reescrita", "Média", "Probabilidade", "Juros simples"]);
if (bank.some(q => q.subject === "Raciocínio Lógico" && isOfficialQuestion(q))) {
  throw new Error("Raciocínio Lógico não pode entrar na matriz oficial.");
}
if (bank.some(q => complementaryTopics.has(q.topic) && isOfficialQuestion(q))) {
  throw new Error("Um tópico complementar está entrando na matriz oficial.");
}
if (
  officialCounts["Português"] < 15 ||
  officialCounts["Matemática"] < 15 ||
  officialCounts["Conhecimentos Técnicos"] < 30 ||
  officialCounts["Raciocínio Lógico"]
) {
  throw new Error("Banco oficial não atende à matriz de 15/15/30 ou inclui Raciocínio Lógico.");
}
if (
  !app.includes('weightedDailySample(P,5,performance)') ||
  !app.includes('weightedDailySample(M,5,performance)') ||
  !app.includes('weightedDailySample(T,10,performance)') ||
  !app.includes('bank.filter(isOfficialQuestion)') ||
  !app.includes('bank.some(b=>b.text===q.text&&isOfficialQuestion(b))')
) {
  throw new Error("Treinos oficiais não estão filtrados ou a proporção diária não é 5/5/10.");
}
if (!app.includes('correct>=18') || !app.includes('officialScores.every(x=>x.correct>=1)')) {
  throw new Error("Critérios mínimos de aprovação do edital não estão validados no simulado.");
}

const planStart = app.indexOf("const STUDY_PLAN=");
const planEnd = app.indexOf(";\nconst PLAN_STORAGE_KEY", planStart);
if (planStart < 0 || planEnd < 0) throw new Error("Plano de estudos não encontrado.");
const planLiteral = app.slice("const STUDY_PLAN=".length + planStart, planEnd);
const plan = JSON.parse(planLiteral);
if (plan.length !== 30 || plan.some(day => !Array.isArray(day) || day.length !== 4)) {
  throw new Error("O plano precisa conter 30 dias completos.");
}

const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
if (ids.some((id, i) => ids.indexOf(id) !== i)) throw new Error("Há IDs HTML duplicados.");
for (const id of ["plano", "studyPlan", "planProgressText", "planProgressBar", "resetPlan", "dia-prova"]) {
  if (!html.includes('id="' + id + '"')) throw new Error("Elemento HTML ausente: " + id);
}
const anchors = [...html.matchAll(/href="#([^"]+)"/g)].map(match => match[1]).filter(id => id);
for (const anchor of anchors) {
  if (!ids.includes(anchor) && anchor !== "") throw new Error("Link interno sem destino: #" + anchor);
}
if (!html.includes("31 de janeiro de 2027") || !html.includes("Checklist para o dia da prova") || !html.includes("embalagens de alimentos devem ser transparentes") || !html.includes("documento digital aceito no aplicativo oficial")) {
  throw new Error("Data ou checklist do dia da prova ausente.");
}
if (!css.includes(".plan-day") || !css.includes(".exam-day-card")) {
  throw new Error("Estilos do plano ou do checklist da prova ausentes.");
}

const total = bank.length;
const inventory = "**" + total + " questões autorais**";
if (!readme.includes(inventory)) throw new Error("A contagem do banco no README não acompanha o banco real.");
for (const subject of ["Português", "Matemática", "Conhecimentos Técnicos"]) {
  if (!readme.includes(counts[subject] + " de " + subject)) {
    throw new Error("Inventário do README desatualizado para " + subject + ".");
  }
}
if (!readme.includes(counts["Raciocínio Lógico"] + " questões complementares de Raciocínio Lógico")) {
  throw new Error("Inventário do README desatualizado para Raciocínio Lógico.");
}

console.log("Validação concluída.");
console.log("Banco:", total, "questões", JSON.stringify(counts));
console.log("Matriz oficial disponível:", JSON.stringify(officialCounts));
console.log("Plano:", plan.length, "dias");
console.log("Questões inválidas: 0 | Enunciados duplicados: 0 | IDs HTML duplicados: 0");
