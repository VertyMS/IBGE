const fs = require("node:fs");
const vm = require("node:vm");

const app = fs.readFileSync("assets/app.js", "utf8");
const html = fs.readFileSync("ibge/index.html", "utf8");
const css = fs.readFileSync("assets/style.css", "utf8");
const readme = fs.readFileSync("README.md", "utf8");

new Function(app);
const appDomRefs = [...app.matchAll(/\$\(["']([^"']+)["']\)/g)].map(match => match[1]);
const optionalAppDomRefs = new Set(["subjectChart"]);
for (const id of appDomRefs) {
  if (!html.includes('id="' + id + '"') && !optionalAppDomRefs.has(id)) {
    throw new Error("O app.js referencia um elemento ausente na área IBGE: " + id);
  }
}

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

const routePages = ["index.html", "livros.html", "autor.html", "colecao.html", "leitor.html", "ibge/index.html"];
const pathLib = require("node:path");
for (const page of routePages) {
  const source = fs.readFileSync(page, "utf8");
  for (const match of source.matchAll(/href=["']([^"']+)["']/g)) {
    const href = match[1];
    if (!href || /^(?:https?:|mailto:|tel:|#|javascript:|data:)/i.test(href)) continue;
    const target = href.split(/[?#]/)[0];
    if (!target) continue;
    const resolved = pathLib.resolve(pathLib.dirname(page), target);
    if (!fs.existsSync(resolved)) throw new Error("Rota ou recurso interno inexistente em " + page + ": " + href);
  }
}
const readerJs = fs.readFileSync("assets/leitor.js", "utf8");
const readerHtml = fs.readFileSync("leitor.html", "utf8");
const readerRefs = [...readerJs.matchAll(/\$\(["']([^"']+)["']\)/g)].map(match => match[1]);
for (const id of readerRefs) {
  if (!readerHtml.includes('id="' + id + '"')) throw new Error("O leitor de PDF referencia um controle ausente: " + id);
}

const total = bank.length;
if (!readme.includes("# HARP") || !readme.includes("Área de estudos IBGE") || !readme.includes("/ibge/")) {
  throw new Error("README não apresenta HARP como plataforma principal e IBGE como área interna.");
}



const librarySource = fs.readFileSync("assets/biblioteca.js", "utf8");
const libraryContext = { window: {} };
vm.runInNewContext(librarySource, libraryContext);
const library = libraryContext.window.IBGELibrary;
if (!library || !Array.isArray(library.authors)) {
  throw new Error("Catálogo da biblioteca não foi carregado.");
}
if (library.authors.length !== 42) {
  throw new Error("A biblioteca deve preservar os 42 autores cadastrados; encontrados: " + library.authors.length + ".");
}
const authorSlugs = new Set();
let libraryBookCount = 0;
for (const author of library.authors) {
  if (!author.slug || !author.name || !author.biography || !Array.isArray(author.books) || !author.books.length) {
    throw new Error("Cadastro incompleto de autor: " + (author.slug || author.name || "sem identificação"));
  }
  if (authorSlugs.has(author.slug)) throw new Error("Slug de autor duplicado: " + author.slug);
  authorSlugs.add(author.slug);
  if (new Set(author.books).size !== author.books.length) throw new Error("Obras duplicadas em " + author.name);
  for (const title of author.featured || []) {
    if (!author.books.includes(title)) throw new Error("Obra famosa fora da coleção de " + author.name + ": " + title);
  }
  libraryBookCount += author.books.length;
}
if (libraryBookCount !== 308) throw new Error("A biblioteca deve preservar as 308 obras cadastradas; encontradas: " + libraryBookCount + ".");
for (const [kind, links] of [["PDF", library.pdfs || {}], ["edição", library.editions || {}], ["PDF em partes", library.pdfParts || {}]]) {
  for (const key of Object.keys(links)) {
    const [slug, title, language, ...extra] = key.split("|");
    const author = library.authors.find(item => item.slug === slug);
    if (!author || !author.books.includes(title) || !["pt", "en"].includes(language) || extra.length) {
      throw new Error("Link de " + kind + " sem obra/autoria/idioma válidos: " + key);
    }
    const urls = Array.isArray(links[key]) ? links[key].map(part => part.url) : [links[key]];
    if (!urls.length || urls.some(url => !/^https:\/\//.test(url))) throw new Error("Link externo inválido: " + key);
  }
}
const localPdfEntries = Object.entries(library.localPdfs || {});
if (!localPdfEntries.length) throw new Error("Nenhum PDF local foi cadastrado na biblioteca.");
for (const [key, relativePath] of localPdfEntries) {
  const [slug, title, language, ...extra] = key.split("|");
  const author = library.authors.find(item => item.slug === slug);
  if (!author || !author.books.includes(title) || !["pt", "en"].includes(language) || extra.length) {
    throw new Error("PDF local sem obra/autoria/idioma válidos: " + key);
  }
  if (typeof relativePath !== "string" || !relativePath.startsWith("assets/books/") || relativePath.includes("..")) {
    throw new Error("Caminho de PDF local inválido: " + relativePath);
  }
  const path = require("node:path");
  const pdfPath = path.resolve(relativePath);
  const rootPath = path.resolve(".");
  if (!pdfPath.startsWith(rootPath + path.sep) || !fs.existsSync(pdfPath)) {
    throw new Error("PDF cadastrado não foi hospedado: " + relativePath);
  }
  if (fs.readFileSync(pdfPath).subarray(0, 5).toString("ascii") !== "%PDF-") {
    throw new Error("Arquivo local não é um PDF válido: " + relativePath);
  }
}
console.log("PDFs locais verificados:", localPdfEntries.length);
const libraryPages = ["livros.html", "autor.html", "colecao.html"];
for (const page of libraryPages) {
  const source = fs.readFileSync(page, "utf8");
  const ids = [...source.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  if (ids.some((id, index) => ids.indexOf(id) !== index)) throw new Error("IDs HTML duplicados em " + page);
  if (!source.includes("biblioteca.js")) throw new Error("Catálogo não incluído em " + page);
  const inlineScripts = [...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(match => match[1]).filter(script => script.trim());
  for (const script of inlineScripts) new Function(script);
}
const booksPage = fs.readFileSync("livros.html", "utf8");
if (!booksPage.includes('author.books.join(" ")')) throw new Error("A busca da biblioteca não indexa os títulos das obras.");
if (!html.includes("Edital nº 03/2026") || !html.includes("Conhecimentos Técnicos") || !html.includes("Checklist para o dia da prova")) throw new Error("Área IBGE sem os conteúdos e materiais de estudo essenciais.");
for (const id of ["authorGrid", "authorSearch", "authorCount", "authorEmpty"]) {
  if (!booksPage.includes('id="' + id + '"')) throw new Error("Elemento da lista de autores ausente: " + id);
}
const collectionPage = fs.readFileSync("colecao.html", "utf8");
for (const id of ["filter", "resultCount", "featuredBooks", "otherBooks", "empty"]) {
  if (!collectionPage.includes('id="' + id + '"')) throw new Error("Elemento da coleção de livros ausente: " + id);
}
if (!collectionPage.includes("assets/covers/manifest.json") || !collectionPage.includes("coverManifest.covers")) {
  throw new Error("A coleção precisa carregar as capas locais do manifesto.");
}
const coverManifestPath = "assets/covers/manifest.json";
if (fs.existsSync(coverManifestPath)) {
  const coverManifest = JSON.parse(fs.readFileSync(coverManifestPath, "utf8"));
  let localCoverCount = 0;
  for (const [slug, books] of Object.entries(coverManifest.covers || {})) {
    const author = library.authors.find(item => item.slug === slug);
    if (!author) throw new Error("Manifesto de capas contém autor inexistente: " + slug);
    for (const [title, cover] of Object.entries(books || {})) {
      if (!author.books.includes(title)) throw new Error("Capa vinculada a obra inexistente: " + slug + " / " + title);
      if (!cover.path || !cover.path.startsWith("assets/covers/") || !fs.existsSync(cover.path)) {
        throw new Error("Arquivo local da capa ausente: " + slug + " / " + title);
      }
      const imageBytes = fs.readFileSync(cover.path);
      const validImage = imageBytes.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff])) ||
        imageBytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])) ||
        imageBytes.subarray(0, 4).toString() === "RIFF" && imageBytes.subarray(8, 12).toString() === "WEBP" ||
        ["GIF87a", "GIF89a"].includes(imageBytes.subarray(0, 6).toString()) ||
        imageBytes.subarray(0, 256).toString("utf8").includes("<svg");
      if (!validImage) throw new Error("Arquivo de capa não é uma imagem válida: " + cover.path);
      localCoverCount++;
    }
  }
  if (localCoverCount !== libraryBookCount) throw new Error("A biblioteca precisa ter uma miniatura local para cada obra: " + localCoverCount + "/" + libraryBookCount + ".");
  let localPortraitCount = 0;
  for (const [slug, portrait] of Object.entries(coverManifest.portraits || {})) {
    if (!library.authors.some(author => author.slug === slug)) throw new Error("Retrato vinculado a autor inexistente: " + slug);
    if (!portrait.path || !portrait.path.startsWith("assets/covers/") || !fs.existsSync(portrait.path)) {
      throw new Error("Arquivo local do retrato ausente: " + slug);
    }
    const bytes = fs.readFileSync(portrait.path);
    const validImage = bytes.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff])) ||
      bytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])) ||
      bytes.subarray(0, 4).toString() === "RIFF" && bytes.subarray(8, 12).toString() === "WEBP" ||
      ["GIF87a", "GIF89a"].includes(bytes.subarray(0, 6).toString()) ||
      bytes.subarray(0, 256).toString("utf8").includes("<svg");
    if (!validImage) throw new Error("Arquivo de retrato não é uma imagem válida: " + portrait.path);
    localPortraitCount++;
  }
  if (localPortraitCount !== 42) throw new Error("A biblioteca deve manter 42 retratos locais; encontrados: " + localPortraitCount + ".");
  if (!booksPage.includes("assets/covers/manifest.json") || !booksPage.includes("localMedia.portraits")) {
    throw new Error("A lista de autores não carrega retratos locais.");
  }
  console.log("Mídia local verificada:", localCoverCount, "capas,", localPortraitCount, "retratos | sem capa:", (coverManifest.missing || []).length, "| sem retrato:", (coverManifest.missing_portraits || []).length);
}
const authorPage = fs.readFileSync("autor.html", "utf8");
if (!authorPage.includes("catalog?.authors?") || !authorPage.includes("img.onerror=null") || !authorPage.includes("data.portraits?.[author.slug]")) {
  throw new Error("O perfil do autor precisa tratar catálogo ausente e usar o retrato local.");
}

console.log("Validação concluída.");
console.log("Banco:", total, "questões", JSON.stringify(counts));
console.log("Matriz oficial disponível:", JSON.stringify(officialCounts));
console.log("Plano:", plan.length, "dias");
console.log("Biblioteca:", library.authors.length, "autores e", libraryBookCount, "obras; PDFs locais:", localPdfEntries.length, "; links e rotas validados.");
console.log("Questões inválidas: 0 | Enunciados duplicados: 0 | IDs HTML duplicados: 0");
