"use strict";
/* ============================================================
   TNCSC ID Card Studio — front end
   The ID card is drawn as SVG in a 350 × 555 design space
   (CR-80 portrait). Positions were measured from the reference
   front/back screenshots; texts with a fixed width use SVG
   textLength so they land on the same pixels on every machine.
   ============================================================ */

const FIELDS = ["name","designation","ecpf_no","address_line1","address_line2","address_taluk","address_district","address_pincode","contact_no1","contact_no2","blood_group","dob","aadhaar_no","photo_path","signature_path"];
const LABELS = {name:"Employee full name",designation:"Designation",ecpf_no:"ECPF number",address_line1:"Door / street",address_line2:"Area / village",address_taluk:"Taluk",address_district:"District",address_pincode:"Pincode",contact_no1:"Primary mobile",contact_no2:"Alternate mobile",blood_group:"Blood group",dob:"Date of birth",aadhaar_no:"Aadhaar number",photo_path:"Photo path",signature_path:"Signature path"};
let REGIONS = {name:[.415,.142,.565,.047],designation:[.415,.208,.565,.047],ecpf_no:[.373,.276,.311,.049],address_line1:[.414,.357,.566,.054],address_line2:[.414,.395,.566,.04],address_taluk:[.414,.423,.566,.041],address_district:[.414,.451,.566,.042],address_pincode:[.518,.469,.38,.041],contact_no1:[.415,.499,.34,.042],contact_no2:[.415,.531,.34,.041],blood_group:[.33,.559,.34,.048],dob:[.415,.615,.34,.054],aadhaar_no:[.36,.676,.57,.08],photo_path:[.004,.013,.16,.15],signature_path:[.53,.86,.31,.07]};

/* ---------- card artwork constants ---------- */
const ASSET = "/assets/card/";
const BRANCHES = {
  north: {
    label: "Chennai - North",
    regionLine: "CHENNAI - NORTH",
    authority: ["DRO / Senior Regional Manager"],
    signature: "signature_north.png" // North's issuing authority signs in green ink
  },
  south: {
    label: "Chennai - South",
    regionLine: "CHENNAI - SOUTH",
    authority: ["REGIONAL MANAGER /", "DEPUTY COLLECTOR"],
    signature: "signature_south.png" // South's issuing authority signs in blue ink
  }
};
const BLOOD_GROUPS = ["A +ve","A -ve","B +ve","B -ve","AB +ve","AB -ve","O +ve","O -ve","A1 +ve","A1 -ve","A1B +ve","A1B -ve"];
const DESIGNATION_GROUPS = [
  {color: "Green", options: [
    ["BILL CLERK", "Bill Clerk (Green)"],
    ["PACKER", "Packer (Green)"],
    ["ASSISTANT", "Assistant (Green)"],
    ["JUNIOR ASSISTANT", "Junior Assistant (Green)"],
  ]},
  {color: "Blue", options: [
    ["SUPERINTENDENT", "Superintendent (Blue)"],
  ]},
  {color: "Red", options: [
    ["MANAGER", "Manager (Red)"],
    ["DEPUTY MANAGER", "Deputy Manager (Red)"],
  ]},
];
const PRESET_DESIGNATIONS = new Set(DESIGNATION_GROUPS.flatMap(g => g.options.map(([v]) => v)));
const ROLE_PATTERNS = [
  ["red", /\b(?:DEPUTY\s+)?MANAGER\b|\bDEPUTY\s+COLLECTOR\b/],
  ["blue", /\b(?:SUPERINTENDENT|SUPDT)\b/],
  ["green", /\b(?:BILL\s*CLERK|PACKER|(?:JUNIOR\s+)?ASSISTANT|ASST)\b|(?<![A-Z0-9])J\.?\s*A\.?(?![A-Z0-9])/]
];
function designationColor(designation){
  const text = String(designation || "").toUpperCase().replace(/\s+/g, " ").trim();
  for(const [color, re] of ROLE_PATTERNS) if(re.test(text)) return color;
  return null;
}

const CARD = {
  w: 350, h: 555,
  // [text, centre-x, baseline-y, measured width]  (white bold, 11.2px)
  issuer: [
    ["TAMIL NADU CIVIL",               180,   34.5, 100],
    ["SUPPLIES CORPORATION",           179.5, 48,   144],
    ["CHENNAI - NORTH",                180,   61.5, 101],
    ["9, Conron Smith Road,",          174.2, 75,   119],
    ["Gopalapuram, Chennai - 600 086.",174.5, 88.5, 175],
    ["Ph : 2835 1504 / 14 / 65",       175.5, 102,  122]
  ],
  backNote: ["The responsibility of a preservation of the I.D.", "Card is on the Card Holder It is not Transferable"]
};
const BLANK_IMG = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
const BACK_FIELDS = new Set(["address_line1","address_line2","address_taluk","address_district","address_pincode","contact_no1","contact_no2","blood_group","dob","aadhaar_no"]);

/* ---------- state ---------- */
let current = Object.fromEntries(FIELDS.map(k=>[k,""]));
let cardColor = "blue", cardBranch = "north", previousMapped = false;
let hasScan = false, saveTimer, previewTimer, cropTimer, dirty = false, editVersion = 0, previewVersion = 0, saving = Promise.resolve();
let mediaTag = Date.now(), view = "flip", lastValues = {};
const overrides = {photo:null, signature:null};
const el = id => document.getElementById(id);
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");

/* ---------- api + feedback ---------- */
async function api(path, data, raw=false){
  const options = {method:"POST", headers:{"X-App-Token":window.APP_TOKEN}};
  if(raw){options.body = data.bytes; options.headers["X-Filename"] = data.filename;}
  else{options.headers["Content-Type"] = "application/json"; options.body = JSON.stringify(data);}
  const response = await fetch(path, options);
  if(!response.ok){let message; try{message = (await response.json()).error;}catch{message = response.statusText;} throw new Error(message || "Request failed");}
  return response;
}
function status(text){
  const s = el("status"); s.textContent = text;
  s.dataset.tone = /(…|\.\.\.)$/.test(text) ? "busy" : /fail|lost|error|correct|unable|denied/i.test(text) ? "warn" : "ok";
}
function note(text){el("extraction-note").textContent = text;}
let toastTimer;
function toast(text){const t = el("toast"); t.textContent = text; t.classList.add("show"); clearTimeout(toastTimer); toastTimer = setTimeout(()=>t.classList.remove("show"), 2600);}
async function withState(button, job){
  if(button.dataset.state) return;
  button.dataset.state = "loading";
  let ok = false;
  try{ok = await job();}finally{
    if(ok !== false){button.dataset.state = "done"; setTimeout(()=>{delete button.dataset.state;}, 1100);}
    else delete button.dataset.state;
  }
}

/* ============================================================
   CARD RENDERING
   ============================================================ */
function frontSVG(){
  const issuer = CARD.issuer.map(([t,cx,y,w], i) =>
    `<text ${i === 2 ? 'data-bind="branch-line" ' : ""}x="${(cx-w/2).toFixed(1)}" y="${y}" font-size="11.2" font-weight="700" fill="#fff" textLength="${w}" lengthAdjust="spacingAndGlyphs">${esc(t)}</text>`).join("");
  return `<svg class="idcard" data-side="front" data-color="green" viewBox="0 0 ${CARD.w} ${CARD.h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Front of the employee ID card">
  <defs><clipPath id="photo-clip"><rect x="112" y="136" width="126" height="169" rx="7.4"/></clipPath></defs>
  <rect width="${CARD.w}" height="${CARD.h}" fill="#fff"/>
  <rect class="c-fill" width="${CARD.w}" height="121"/>
  <image href="${ASSET}emblem_left.png" x="16" y="25" width="63" height="71"/>
  <image href="${ASSET}emblem_right.png" x="267" y="29" width="58" height="65"/>
  ${issuer}
  <rect class="c-stroke" x="111" y="135" width="128" height="171" rx="8.5" fill="#f4f8f5" stroke-width="2.2"/>
  <image data-media="photo" href="${BLANK_IMG}" x="112" y="136" width="126" height="169" preserveAspectRatio="xMidYMid slice" clip-path="url(#photo-clip)"/>
  <text data-bind="name" class="c-fill" x="170.5" y="339" text-anchor="middle" font-size="21" font-weight="700"></text>
  <text data-bind="designation" class="c-fill" x="170.5" y="373" text-anchor="middle" font-size="21" font-weight="700"></text>
  <text data-bind="ecpf" class="c-fill" x="170.5" y="408" text-anchor="middle" font-size="21" font-weight="700"></text>
  <image data-bind="auth-signature" href="${ASSET}signature_north.png" x="212" y="449" width="100" height="40" preserveAspectRatio="xMidYMid meet" style="mix-blend-mode:multiply"/>
  <rect class="c-fill" y="491" width="${CARD.w}" height="21"/>
  <text x="196" y="504.5" font-size="12.5" font-weight="700" fill="#fff" textLength="103" lengthAdjust="spacingAndGlyphs">Issuing Authority</text>
  <text data-bind="authority-1" class="c-fill" x="247" y="524.2" text-anchor="middle" font-size="13.2"></text>
  <text data-bind="authority-2" class="c-fill" x="247" y="537.5" text-anchor="middle" font-size="11.2" font-weight="700"></text>
  <rect x=".5" y=".5" width="${CARD.w-1}" height="${CARD.h-1}" fill="none" stroke="#1d2420" stroke-width="1"/>
  <g class="hits">
    <rect class="hit" data-f="name" x="20" y="319" width="301" height="28" rx="4"/>
    <rect class="hit" data-f="designation" x="20" y="353" width="301" height="28" rx="4"/>
    <rect class="hit" data-f="ecpf_no" x="20" y="388" width="301" height="28" rx="4"/>
    <rect class="hit" data-f="photo_path" data-drop="photo" x="107" y="131" width="136" height="180" rx="9"/>
  </g>
</svg>`;
}
function backSVG(){
  const labels = [["Address",97,62],["Contact No.",230,89],["Blood Group",287,95],["Date of Birth",325,93],["Aadhar No.",363,85]];
  const rows = labels.map(([t,y,w]) => `<text x="28" y="${y}" font-size="16.8" fill="#333233" stroke="#333233" stroke-width=".25" textLength="${w}" lengthAdjust="spacingAndGlyphs">${t}</text><text x="146" y="${y}" font-size="16.8" fill="#414041">:</text>`).join("");
  const note = CARD.backNote.map((t,i) => `<text x="40" y="${[502,519][i]}" font-size="11.6" font-weight="700" fill="#fff" textLength="266" lengthAdjust="spacingAndGlyphs">${esc(t)}</text>`).join("");
  return `<svg class="idcard" data-side="back" data-color="green" viewBox="0 0 ${CARD.w} ${CARD.h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Back of the employee ID card">
  <rect width="${CARD.w}" height="${CARD.h}" fill="#fff"/>
  <rect class="c-fill" width="${CARD.w}" height="57"/>
  ${rows}
  <g id="addr-lines" transform="matrix(.955 0 0 1 7.155 0)"></g>
  <text data-bind="contact" x="159" y="230" font-size="16.8" class="c-fill val" transform="matrix(.955 0 0 1 7.155 0)"></text>
  <text data-bind="blood" x="159" y="287" font-size="16.8" class="c-fill val" transform="matrix(.955 0 0 1 7.155 0)"></text>
  <text data-bind="dob" x="159" y="325" font-size="16.8" class="c-fill val" transform="matrix(.955 0 0 1 7.155 0)"></text>
  <text data-bind="aadhaar" x="159" y="363" font-size="16.8" class="c-fill val" transform="matrix(.955 0 0 1 7.155 0)"></text>
  <text id="probe" x="0" y="0" font-size="16.8" visibility="hidden"> </text>
  <image data-media="signature" href="${BLANK_IMG}" x="162" y="429" width="159" height="40" preserveAspectRatio="xMidYMid meet" style="mix-blend-mode:multiply"/>
  <text class="c-fill" x="199" y="482" font-size="12.5" font-weight="700" textLength="122" lengthAdjust="spacingAndGlyphs">Holder’s Signature</text>
  <rect class="c-fill" y="489" width="${CARD.w}" height="66"/>
  ${note}
  <rect x=".5" y=".5" width="${CARD.w-1}" height="${CARD.h-1}" fill="none" stroke="#1d2420" stroke-width="1"/>
  <g class="hits">
    <rect class="hit" data-f="address_line1 address_line2 address_taluk address_district address_pincode" x="20" y="80" width="324" height="130" rx="4"/>
    <rect class="hit" data-f="contact_no1 contact_no2" x="20" y="211" width="324" height="25" rx="4"/>
    <rect class="hit" data-f="blood_group" x="20" y="268" width="324" height="25" rx="4"/>
    <rect class="hit" data-f="dob" x="20" y="306" width="324" height="25" rx="4"/>
    <rect class="hit" data-f="aadhaar_no" x="20" y="344" width="324" height="25" rx="4"/>
    <rect class="hit" data-f="signature_path" data-drop="signature" x="158" y="425" width="168" height="48" rx="4"/>
  </g>
</svg>`;
}

/* text helpers */
function parseDob(v){
  const m = /^(\d{1,2})\s*[\/.-]\s*(\d{1,2})\s*[\/.-]\s*(\d{4})$/.exec(String(v || "").trim());
  if(!m) return null;
  const d = +m[1], mo = +m[2], y = +m[3];
  const date = new Date(y, mo - 1, d);
  if(date.getFullYear() !== y || date.getMonth() !== mo - 1 || date.getDate() !== d || date > new Date()) return null;
  return `${String(d).padStart(2, "0")}/${String(mo).padStart(2, "0")}/${y}`;
}
const normalizeDob = v => parseDob(v) ?? String(v || "").trim();
const fmtDob = v => normalizeDob(v).replace(/\//g, ".");
const fmtBlood = v => { const m = /^([A-Za-z0-9]+)\s*([+-])\s*ve$/i.exec(v.trim()); return m ? `‘${m[1].toUpperCase()}’ ${m[2]}ve` : v; };
const fmtAadhaar = v => { const d = v.replace(/\s+/g,""); return /^\d{12}$/.test(d) ? d.replace(/(\d{4})(?=\d)/g,"$1 ") : v; };
const withComma = s => s.replace(/[,.\s]+$/,"") + ",";
const withTag = (s, tag) => new RegExp(`\\(\\s*${tag}\\s*\\)`, "i").test(s) ? s : `${s} (${tag})`;

function setText(svg, bind, value, placeholder, maxWidth){
  const node = svg.querySelector(`[data-bind="${bind}"]`); if(!node) return;
  const has = !!value;
  node.textContent = has ? value : placeholder;
  node.classList.toggle("ph", !has);
  node.removeAttribute("textLength"); node.removeAttribute("lengthAdjust");
  if(maxWidth){
    const w = node.getComputedTextLength ? node.getComputedTextLength() : 0;
    if(w > maxWidth){node.setAttribute("textLength", maxWidth); node.setAttribute("lengthAdjust", "spacingAndGlyphs");}
  }
}
function wrapText(probe, text, max){
  const width = t => { probe.textContent = t; const w = probe.getComputedTextLength(); return w || t.length * 8.6; };
  const lines = []; let line = "";
  for(const word of text.split(/\s+/).filter(Boolean)){
    const test = line ? `${line} ${word}` : word;
    if(line && width(test) > max){lines.push(line); line = word;} else line = test;
  }
  if(line) lines.push(line);
  return lines;
}
function renderCards(changedKey){
  const r = formRecord();
  const front = el("front-mount").querySelector("svg"), back = el("back-mount").querySelector("svg");
  if(!front || !back) return;
  front.dataset.color = back.dataset.color = cardColor;
  const branchCfg = BRANCHES[cardBranch] || BRANCHES.north;
  const branchNode = front.querySelector('[data-bind="branch-line"]');
  if(branchNode) branchNode.textContent = branchCfg.regionLine;
  const sigNode = front.querySelector('[data-bind="auth-signature"]');
  if(sigNode) sigNode.setAttribute("href", ASSET + branchCfg.signature);
  const auth1 = front.querySelector('[data-bind="authority-1"]'), auth2 = front.querySelector('[data-bind="authority-2"]');
  if(auth1 && auth2){
    if(branchCfg.authority.length === 1){
      auth1.textContent = branchCfg.authority[0];
      auth1.setAttribute("y", "524.2"); auth1.setAttribute("font-size", "13"); auth1.removeAttribute("font-weight");
      auth2.textContent = "";
    }else{
      auth1.textContent = branchCfg.authority[0];
      auth1.setAttribute("y", "523.5"); auth1.setAttribute("font-size", "11"); auth1.setAttribute("font-weight", "700");
      auth2.textContent = branchCfg.authority[1];
    }
  }
  const v = k => (r[k] || "").trim();

  setText(front, "name", v("name").toUpperCase(), "EMPLOYEE NAME", 300);
  setText(front, "designation", v("designation").toUpperCase(), "DESIGNATION", 300);
  setText(front, "ecpf", v("ecpf_no") ? `ECPF No. : ${v("ecpf_no")}` : "", "ECPF No. : 000000", 300);

  const contact = [v("contact_no1"), v("contact_no2")].filter(Boolean).join(", ");
  setText(back, "contact", contact, "Mobile number", 190);
  setText(back, "blood", v("blood_group") ? fmtBlood(v("blood_group")) : "", "Blood group", 180);
  setText(back, "dob", v("dob") ? fmtDob(v("dob")) : "", "DD.MM.YYYY", 180);
  setText(back, "aadhaar", v("aadhaar_no") ? fmtAadhaar(v("aadhaar_no")) : "", "0000 0000 0000", 180);

  // address block: wrapped lines, 19.4px pitch, same baselines as the reference card
  const probe = back.querySelector("#probe"), group = back.querySelector("#addr-lines");
  const parts = [];
  if(v("address_line1")) parts.push(withComma(v("address_line1")));
  if(v("address_line2")) parts.push(withComma(v("address_line2")));
  if(v("address_taluk")) parts.push(withComma(withTag(v("address_taluk"), "tk")));
  if(v("address_district")) parts.push(withComma(withTag(v("address_district"), "dt")));
  let lines = parts.flatMap(p => wrapText(probe, p, 190));
  if(v("address_pincode")) lines.push(`Pincode : ${v("address_pincode")}.`);
  const empty = !lines.length;
  if(empty) lines = ["Address"];
  lines = lines.slice(0, 7);
  const pitch = lines.length > 6 ? 18.1 : 19.4;
  group.innerHTML = lines.map((l, i) => `<text x="159" y="${(97 + i * pitch).toFixed(1)}" font-size="16.8" class="${empty ? "ph" : "c-fill val"}">${esc(l)}</text>`).join("");

  if(changedKey) flashField(changedKey);
}
function flashField(key){
  document.querySelectorAll(`.hit[data-f~="${key}"]`).forEach(h => {h.classList.remove("flash"); void h.getBoundingClientRect(); h.classList.add("flash");});
}
function setActive(key){
  document.querySelectorAll(".hit.on").forEach(h => h.classList.remove("on"));
  if(key) document.querySelectorAll(`.hit[data-f~="${key}"]`).forEach(h => h.classList.add("on"));
}

/* ---------- stage: flip / views / tilt ---------- */
function setSide(side){
  const stage = el("stage"); stage.dataset.side = side;
  el("tab-front").setAttribute("aria-selected", side === "front");
  el("tab-back").setAttribute("aria-selected", side === "back");
}
function setView(next){
  view = next; const stage = el("stage"); stage.dataset.view = next;
  el("proof").hidden = next !== "proof";
  if(next === "proof") preview(); else requestAnimationFrame(() => renderCards());
}
function initStage(){
  el("front-mount").innerHTML = frontSVG();
  el("back-mount").innerHTML = backSVG();
  document.querySelectorAll('input[name="view"]').forEach(r => r.addEventListener("change", () => r.checked && setView(r.value)));
  el("tab-front").onclick = () => setSide("front");
  el("tab-back").onclick = () => setSide("back");
  el("flip").onclick = () => setSide(el("stage").dataset.side === "front" ? "back" : "front");
  const scene = el("card-scene"), flipper = el("flipper");
  flipper.addEventListener("click", e => { if(view === "flip" && !e.target.closest("[data-drop]")) el("flip").click(); });
  if(!reduceMotion){
    scene.addEventListener("pointermove", e => {
      if(view !== "flip" || e.pointerType === "touch") return;
      const b = flipper.getBoundingClientRect();
      const x = Math.min(1, Math.max(0, (e.clientX - b.left) / b.width)), y = Math.min(1, Math.max(0, (e.clientY - b.top) / b.height));
      flipper.classList.add("tracking");
      flipper.style.setProperty("--ry", `${((x - .5) * 14).toFixed(2)}deg`);
      flipper.style.setProperty("--rx", `${(-(y - .5) * 10).toFixed(2)}deg`);
      const sx = el("stage").dataset.side === "back" ? 100 - x * 100 : x * 100;
      document.querySelectorAll(".card-mount").forEach(m => {m.style.setProperty("--mx", `${sx}%`); m.style.setProperty("--my", `${y * 100}%`);});
    });
    scene.addEventListener("pointerleave", () => {flipper.classList.remove("tracking"); flipper.style.setProperty("--ry", "0deg"); flipper.style.setProperty("--rx", "0deg");});
  }
  // drag an image straight onto the photo or signature area
  const stage = el("stage");
  stage.addEventListener("dragover", e => {
    const t = e.target.closest && e.target.closest("[data-drop]");
    if(t && [...(e.dataTransfer?.types || [])].includes("Files")){e.preventDefault(); document.querySelectorAll(".hit.drop").forEach(h => h.classList.remove("drop")); document.querySelectorAll(`.hit[data-drop="${t.dataset.drop}"]`).forEach(h => h.classList.add("drop"));}
  });
  stage.addEventListener("dragleave", e => { if(!stage.contains(e.relatedTarget)) document.querySelectorAll(".hit.drop").forEach(h => h.classList.remove("drop")); });
  stage.addEventListener("drop", e => {
    const t = e.target.closest && e.target.closest("[data-drop]");
    document.querySelectorAll(".hit.drop").forEach(h => h.classList.remove("drop"));
    if(t && e.dataTransfer.files[0]){e.preventDefault(); setOverride(t.dataset.drop, e.dataTransfer.files[0]);}
  });
}

/* ============================================================
   PHOTO / SIGNATURE SOURCES
   priority: replacement  >  scan crop from the backend  >  bundled default
   ============================================================ */
function pickFirst(urls){
  return new Promise(resolve => {
    let i = 0;
    const next = () => {
      if(i >= urls.length) return resolve(urls[urls.length - 1]);
      const img = new Image(); img.onload = () => resolve(urls[i]); img.onerror = () => {i++; next();}; img.src = urls[i];
    };
    next();
  });
}
async function applyMedia(){
  const tag = mediaTag;
  const sourcesFor = kind => overrides[kind] ? [overrides[kind]] : [...(hasScan ? [`/api/media/${kind}?t=${tag}`] : []), BLANK_IMG];
  for(const node of document.querySelectorAll("[data-media]")){
    const kind = node.dataset.media;
    pickFirst(sourcesFor(kind)).then(url => {if(tag === mediaTag) node.setAttribute("href", url);});
  }
  for(const kind of ["photo","signature"]){
    pickFirst(sourcesFor(kind)).then(url => {if(tag === mediaTag) el(`${kind}-preview`).src = url;});
  }
}
async function setOverride(kind, file){
  if(!file || !file.type.startsWith("image/")){status("Choose an image file"); toast("That file is not an image."); return;}
  if(file.size > 12 * 1024 * 1024){status("Image is too large (12 MB max)"); return;}
  status(`Uploading ${kind}…`);
  try{
    const bytes = await file.arrayBuffer();
    const response = await fetch("/api/media/replace", {method:"POST", headers:{"X-App-Token":window.APP_TOKEN, "X-Kind":kind}, body:bytes});
    if(!response.ok){let msg; try{msg = (await response.json()).error;}catch{msg = response.statusText;} throw new Error(msg || "Upload failed");}
    const result = await response.json();
    current = result.record;
    el("photo_path").value = current.photo_path; el("signature_path").value = current.signature_path;
    if(overrides[kind]) URL.revokeObjectURL(overrides[kind]);
    overrides[kind] = URL.createObjectURL(file);
    mediaTag++; applyMedia(); syncOverrideUI(); validate(); schedulePreview();
    setSide(kind === "signature" ? "back" : "front");
    status(`${kind === "photo" ? "Photo" : "Signature"} replaced`);
    toast(`${kind === "photo" ? "Photo" : "Signature"} saved for preview & export.`);
  }catch(error){status(error.message); toast(error.message);}
}
function clearOverride(kind){
  if(overrides[kind]) URL.revokeObjectURL(overrides[kind]);
  overrides[kind] = null; syncOverrideUI();
  if(hasScan) saveCrops(); else{mediaTag++; applyMedia();}
}
function syncOverrideUI(){
  for(const kind of ["photo","signature"]){
    const b = el(`${kind}-replace`), on = !!overrides[kind];
    b.textContent = on ? `Use scan ${kind}` : `Replace ${kind}`;
  }
  el("override-note").hidden = !(overrides.photo || overrides.signature);
}

/* ============================================================
   FORM, VALIDATION, SAVE  (behaviour unchanged)
   ============================================================ */
function formRecord(){
  const r = Object.fromEntries(FIELDS.map(key => [key, el(key).value]));
  r.dob = normalizeDob(r.dob);
  return r;
}
function setBloodGroupValue(value){
  const select = el("blood_group");
  if(!select) return;
  const val = String(value || "").trim();
  const prevTemp = select.querySelector('option[data-temp="1"]');
  if(prevTemp) prevTemp.remove();
  if(val && !BLOOD_GROUPS.includes(val)){
    const opt = document.createElement("option");
    opt.value = val; opt.textContent = val; opt.dataset.temp = "1";
    select.append(opt);
  }
  select.value = val;
}
function setRecord(record){current = record; for(const key of FIELDS){ if(key === "blood_group") setBloodGroupValue(record[key]); else el(key).value = record[key] ?? ""; } syncDesignationControl(); updateColorControl(); validate(); renderCards(); schedulePreview();}
function validField(key, value){
  if(value.includes("\uFFFD")) return "Review OCR";
  if(!value) return key === "contact_no2" ? "optional" : "required";
  if(["ecpf_no","address_pincode","contact_no1","contact_no2","aadhaar_no"].includes(key)){
    const size = {ecpf_no:6,address_pincode:6,contact_no1:10,contact_no2:10,aadhaar_no:12}[key];
    return new RegExp(`^\\d{${size}}$`).test(value) ? "valid" : `${size} digits`;
  }
  if(key === "dob") return parseDob(value) ? "valid" : "DD/MM/YYYY";
  if(key === "blood_group") return /^(A1|A1B|AB|A|B|O) [+-]ve$/.test(value) ? "valid" : "A/B/AB/O ±ve";
  return "valid";
}
function validate(){
  const r = formRecord(), errors = [];
  for(const key of FIELDS){
    const badge = el(`badge-${key}`); if(!badge) continue;
    const result = validField(key, r[key].trim());
    const text = result === "valid" ? "✓ Valid" : result === "optional" ? "Optional" : result === "required" ? "Required" : result;
    badge.className = "badge " + (result === "valid" || result === "optional" ? "valid" : "invalid");
    if(badge.textContent !== text){badge.textContent = text; badge.classList.remove("pop"); void badge.offsetWidth; badge.classList.add("pop");}
    if(result !== "valid" && result !== "optional") errors.push(LABELS[key]);
  }
  const panel = el("issue-panel");
  panel.className = "issue-panel " + (errors.length ? "" : "ok");
  panel.innerHTML = errors.length ? `<strong>${errors.length} fields need review</strong><p>${errors.slice(0,5).join(", ")}${errors.length > 5 ? "…" : ""}</p>` : "<strong>Ready to export</strong><p>Confirm the values against the source form before printing.</p>";
  return errors.length === 0;
}
function drawForm(){
  const form = el("employee-form");
  for(const key of FIELDS){
    const group = document.createElement("div"); group.className = "field-group";
    const label = document.createElement("label"); label.className = "section-label"; label.htmlFor = key; label.textContent = LABELS[key];
    const row = document.createElement("div"); row.className = "field-row";
    const input = document.createElement("input"); input.id = key; input.name = key;
    input.placeholder = key.endsWith("_path") ? "Generated crop path" : `Enter ${LABELS[key].toLowerCase()}`;
    input.readOnly = key.endsWith("_path");
    input.addEventListener("focus", () => {
      focusRegion(key); setActive(key);
      if(view === "flip" && !key.endsWith("_path")) setSide(BACK_FIELDS.has(key) ? "back" : "front");
      if(view === "flip" && key === "signature_path") setSide("back");
      if(view === "flip" && key === "photo_path") setSide("front");
    });
    input.addEventListener("blur", () => {
      setActive(null);
      if(key === "dob"){
        const norm = normalizeDob(input.value);
        if(norm !== input.value){input.value = norm; validate(); renderCards(key);}
      }
    });
    if(key !== "designation"){
      input.addEventListener("input", () => {dirty = true; editVersion++; validate(); renderCards(key); schedulePreview(); scheduleSave();});
    }
    const badge = document.createElement("span"); badge.id = `badge-${key}`; badge.className = "badge";
    if(key === "blood_group"){
      const select = document.createElement("select");
      select.id = key; select.name = key;
      const blank = document.createElement("option"); blank.value = ""; blank.textContent = "Select blood group…";
      select.append(blank);
      for(const bg of BLOOD_GROUPS){
        const opt = document.createElement("option"); opt.value = bg; opt.textContent = bg;
        select.append(opt);
      }
      select.addEventListener("focus", () => { focusRegion(key); setActive(key); if(view === "flip") setSide("back"); });
      select.addEventListener("blur", () => setActive(null));
      select.addEventListener("change", () => {
        const temp = select.querySelector('option[data-temp="1"]');
        if(temp && select.value !== temp.value) temp.remove();
        dirty = true; editVersion++; validate(); renderCards(key); schedulePreview(); scheduleSave();
      });
      row.append(select, badge); group.append(label, row); form.append(group);
      continue;
    }
    if(key === "designation"){
      const select = document.createElement("select");
      select.id = "designation-select"; select.className = "designation-select";
      select.setAttribute("aria-label", LABELS[key]);
      const blank = document.createElement("option"); blank.value = ""; blank.textContent = "Select designation…";
      select.append(blank);
      for(const groupCfg of DESIGNATION_GROUPS){
        const optgroup = document.createElement("optgroup"); optgroup.label = groupCfg.color;
        for(const [val, text] of groupCfg.options){
          const opt = document.createElement("option"); opt.value = val; opt.textContent = text;
          optgroup.append(opt);
        }
        select.append(optgroup);
      }
      const customOpt = document.createElement("option"); customOpt.value = "__custom__"; customOpt.textContent = "Other / custom…";
      select.append(customOpt);
      label.htmlFor = "designation-select";
      input.className = "custom-designation"; input.hidden = true;
      const onFocus = () => { focusRegion(key); setActive(key); if(view === "flip") setSide("front"); };
      select.addEventListener("focus", onFocus);
      select.addEventListener("blur", () => setActive(null));
      select.addEventListener("change", () => {
        if(select.value === "__custom__"){
          input.hidden = false;
          if(PRESET_DESIGNATIONS.has(input.value.trim().toUpperCase())) input.value = "";
          input.focus();
        }else{
          input.hidden = true;
          input.value = select.value;
        }
        onDesignationEdit();
      });
      row.append(select, badge); group.append(label, row, input); form.append(group);
      continue;
    }
    row.append(input, badge); group.append(label, row); form.append(group);
  }
}
function focusRegion(key){
  if(!hasScan) return;
  const [x, y, w, h] = REGIONS[key];
  const box = el("focus-box"), wrap = el("scan-wrap"), viewer = el("viewer");
  box.style.display = "block"; box.style.left = `${x*100}%`; box.style.top = `${y*100}%`; box.style.width = `${w*100}%`; box.style.height = `${h*100}%`;
  viewer.scrollTo({left:Math.max(0, (x+w/2) * wrap.clientWidth - viewer.clientWidth/2), top:Math.max(0, (y+h/2) * wrap.clientHeight - viewer.clientHeight/2), behavior:"smooth"});
}
function refreshMedia(){
  mediaTag = Date.now();
  if(hasScan){el("scan-wrap").style.display = "block"; el("empty-view").style.display = "none"; el("scan-image").src = `/api/media/scan?t=${mediaTag}`;}
  applyMedia();
}
function scheduleSave(){clearTimeout(saveTimer); saveTimer = setTimeout(() => save().catch(() => {}), 800);}
function save(force=false){
  const snapshot = formRecord(), version = editVersion;
  if(!dirty && !force) return saving;
  const job = saving.catch(() => {}).then(async () => {
    try{
      const result = await (await api("/api/save", snapshot)).json();
      current = result.record; if(version === editVersion) dirty = false;
      el("save-state").textContent = "Saved locally"; status("Saved");
    }catch(error){status("Save failed"); el("save-state").textContent = error.message; throw error;}
  });
  saving = job; return job;
}
// The backend render is only needed for the "Print proof" view.
function schedulePreview(){if(view !== "proof") return; clearTimeout(previewTimer); previewTimer = setTimeout(preview, 220);}
async function preview(){
  const version = ++previewVersion;
  try{
    const result = await (await api("/api/preview", {record:formRecord(), card_color:cardColor, branch:cardBranch})).json();
    if(version !== previewVersion) return;
    el("front-card").src = result.front; el("back-card").src = result.back;
  }catch(error){status(`Preview: ${error.message}`);}
}
function syncDesignationControl(){
  const input = el("designation"), select = el("designation-select");
  if(!input || !select) return;
  const val = input.value.trim().toUpperCase();
  if(!val){
    select.value = "";
    input.hidden = true;
  }else if(PRESET_DESIGNATIONS.has(val)){
    select.value = val;
    input.hidden = true;
  }else{
    select.value = "__custom__";
    input.hidden = false;
  }
}
function onDesignationEdit(){
  dirty = true; editVersion++;
  const old = cardColor;
  updateColorControl();
  validate();
  renderCards("designation");
  if(old !== cardColor) setColor(cardColor);
  else schedulePreview();
  scheduleSave();
}
function updateColorControl(){
  const mapped = designationColor(el("designation").value);
  if(mapped) cardColor = mapped;
  else if(previousMapped) cardColor = "blue";
  previousMapped = !!mapped;
  el("card-color").value = cardColor; el("card-color").disabled = !!mapped;
  el("color-dot").dataset.c = cardColor;
}
function updateBranchControl(){
  if(!(cardBranch in BRANCHES)) cardBranch = "north";
  el("card-branch").value = cardBranch;
  el("branch-subtitle").textContent = `${BRANCHES[cardBranch].label} · operator review`;
}
async function setColor(value){
  cardColor = value; updateColorControl(); renderCards();
  try{
    const result = await (await api("/api/color", {card_color:cardColor, designation:el("designation").value})).json();
    cardColor = result.card_color; updateColorControl(); renderCards(); schedulePreview();
  }catch(error){status(error.message);}
}
async function setBranch(value){
  cardBranch = value; updateBranchControl(); renderCards();
  try{
    const result = await (await api("/api/branch", {branch:cardBranch})).json();
    cardBranch = result.branch || "north"; updateBranchControl(); renderCards(); schedulePreview();
  }catch(error){status(error.message);}
}
function syncAI(ai){
  if(!ai) return;
  el("nvidia-badge").textContent = ai.nvidia ? "✓ Configured" : "Not set";
  el("gemini-badge").textContent = ai.gemini ? "✓ Configured" : "Not set";
}
async function saveAIKeys(){
  const payload = {};
  const nv = el("nvidia-key").value.trim(), gm = el("gemini-key").value.trim();
  if(nv) payload.nvidia_key = nv;
  if(gm) payload.gemini_key = gm;
  try{
    const result = await (await api("/api/ai-config", payload)).json();
    syncAI(result.ai);
    el("nvidia-key").value = ""; el("gemini-key").value = "";
    el("ai-panel").hidden = true;
    toast("AI keys applied for this session.");
    return true;
  }catch(error){status(error.message); return false;}
}
function syncOutputDir(data){
  el("output-dir").value = data.output_dir || "";
  el("output-dir-hint").textContent = data.output_dir_effective ? `Files are saved to: ${data.output_dir_effective}` : "";
}
async function setOutputDir(path){
  try{
    const result = await (await api("/api/output-dir", {path})).json();
    syncOutputDir(result);
    status("Output folder updated"); toast("Exports will save to that folder.");
    return true;
  }catch(error){status(error.message); toast(error.message); return false;}
}
async function browseOutputDir(){
  try{
    const result = await (await api("/api/choose-folder", {})).json();
    if(!result.path) return false; // operator cancelled the dialog
    return setOutputDir(result.path);
  }catch(error){status(error.message); return false;}
}
async function loadState(){
  const response = await fetch("/api/state"); const data = await response.json();
  REGIONS = data.regions; hasScan = data.has_scan; cardColor = data.card_color || "blue"; cardBranch = data.branch || "north";
  syncAI(data.ai); syncOutputDir(data);
  setRecord(data.record); updateColorControl(); updateBranchControl(); setCrops(data); refreshMedia();
  if(data.extraction.warning) note(data.extraction.warning);
}
async function importFile(file){
  status("Importing scan…");
  try{
    const bytes = await file.arrayBuffer();
    const result = await (await api("/api/import", {bytes, filename:file.name}, true)).json();
    for(const k of ["photo","signature"]){if(overrides[k]) URL.revokeObjectURL(overrides[k]); overrides[k] = null;}
    syncOverrideUI();
    REGIONS = result.regions || REGIONS; hasScan = true; dirty = false; cardColor = result.card_color || "blue"; cardBranch = result.branch || "north";
    setRecord(result.record); updateBranchControl(); setCrops(result); refreshMedia();
    note("Form imported. Extract or enter values, then verify every field."); status("Scan ready");
    return true;
  }catch(error){status(error.message); return false;}
}
function drawCrops(){
  const container = el("crop-controls");
  for(const kind of ["photo","signature"]){
    const block = document.createElement("div"); block.className = "crop-controls-block";
    const title = document.createElement("strong"); title.textContent = kind === "photo" ? "Photo position" : "Signature position"; block.append(title);
    for(const [index, name] of ["X","Y","Width","Height"].entries()){
      const row = document.createElement("label"); row.className = "crop-control";
      const word = document.createElement("span"); word.textContent = name;
      const slider = document.createElement("input"); slider.type = "range"; slider.min = "0"; slider.max = "1000"; slider.step = "1"; slider.id = `${kind}-${index}`;
      const number = document.createElement("output"); number.id = `${kind}-${index}-value`;
      slider.addEventListener("input", () => {number.textContent = (slider.value/10).toFixed(1) + "%"; clearTimeout(cropTimer); cropTimer = setTimeout(saveCrops, 450);});
      row.append(word, slider, number); block.append(row);
    }
    container.append(block);
  }
}
function setCrops(data){
  for(const kind of ["photo","signature"]){
    const values = data[`${kind}_crop`]; if(!values) continue;
    for(let i = 0; i < 4; i++){const slider = el(`${kind}-${i}`); slider.value = Math.round(values[i]*1000); el(`${kind}-${i}-value`).textContent = (values[i]*100).toFixed(1) + "%";}
  }
}
async function saveCrops(){
  try{
    const data = {};
    for(const kind of ["photo","signature"]) data[`${kind}_crop`] = [0,1,2,3].map(i => +el(`${kind}-${i}`).value / 1000);
    const result = await (await api("/api/crops", data)).json();
    current = result.record; el("photo_path").value = current.photo_path; el("signature_path").value = current.signature_path;
    refreshMedia(); schedulePreview(); status("Crops updated");
  }catch(error){status(error.message);}
}
async function extract(mode="local"){
  if(!hasScan){status("Import a form first"); return false;}
  if(mode === "hybrid" && el("nvidia-badge").textContent !== "✓ Configured" && el("gemini-badge").textContent !== "✓ Configured"){
    el("ai-panel").hidden = false;
    status("Enter NVIDIA or Gemini API key first");
    toast("Add an NVIDIA NIM or Google AI Studio key first.");
    return false;
  }
  clearTimeout(saveTimer); el("employee-form").inert = true;
  status(mode === "hybrid" ? "Extracting with NVIDIA + Gemini…" : "Extracting locally…");
  try{
    await saving.catch(() => {});
    const result = await (await api("/api/extract", {mode})).json();
    dirty = false; REGIONS = result.regions || REGIONS; cardColor = result.card_color || cardColor; cardBranch = result.branch || cardBranch;
    setRecord(result.record); updateBranchControl(); setCrops(result); refreshMedia();
    note(result.extraction.warning + ` Completed in ${result.extraction.seconds}s.`); status("Extraction ready for review");
    return true;
  }catch(error){status(error.message); toast(error.message); return false;}
  finally{el("employee-form").inert = false;}
}
async function exportFile(kind){
  if(!validate()){status("Correct fields before export"); toast("Fix the highlighted fields before exporting."); return false;}
  try{
    clearTimeout(saveTimer); await save(true);
    const response = await api("/api/export", {kind}); const blob = await response.blob();
    const header = response.headers.get("Content-Disposition") || "";
    const filename = /filename="([^"]+)"/.exec(header)?.[1] || "TNCSC_ID_Card";
    const savedHeader = response.headers.get("X-Saved-To");
    const savedTo = savedHeader ? decodeURIComponent(savedHeader) : "";
    const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = filename; anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 15000);
    status(savedTo ? `Saved to ${savedTo}` : "Exported to output folder");
    toast(savedTo ? `Saved ${filename} to ${savedTo}` : `Exported ${filename}`);
    return true;
  }catch(error){status(error.message); return false;}
}

/* ---------- button ripple ---------- */
document.addEventListener("pointerdown", e => {
  const b = e.target.closest && e.target.closest(".button"); if(!b || b.disabled || reduceMotion) return;
  const rect = b.getBoundingClientRect(), size = Math.max(rect.width, rect.height) * 2.2;
  const r = document.createElement("span"); r.className = "ripple";
  r.style.cssText = `width:${size}px;height:${size}px;left:${e.clientX - rect.left - size/2}px;top:${e.clientY - rect.top - size/2}px`;
  b.append(r); r.addEventListener("animationend", () => r.remove());
});

/* ---------- wire up ---------- */
drawForm(); drawCrops(); initStage(); syncOverrideUI();
renderCards();
if(document.fonts && document.fonts.ready) document.fonts.ready.then(() => renderCards());
loadState().catch(error => status(error.message));

el("designation").addEventListener("input", () => {onDesignationEdit();});
el("card-color").addEventListener("change", e => setColor(e.target.value));
el("card-branch").addEventListener("change", e => setBranch(e.target.value));
el("output-dir").addEventListener("change", e => setOutputDir(e.target.value.trim()));
el("output-dir-browse").onclick = e => withState(e.currentTarget, browseOutputDir);
el("file").addEventListener("change", e => {if(e.target.files[0]) withState(e.target.closest(".button"), () => importFile(e.target.files[0]));});
el("zoom").addEventListener("input", e => {el("scan-wrap").style.width = e.target.value + "%"; el("zoom-value").textContent = e.target.value + "%";});
el("extract-local").onclick = e => withState(e.currentTarget, () => extract("local"));
el("extract-hybrid").onclick = e => withState(e.currentTarget, () => extract("hybrid"));
el("ai-toggle").onclick = () => {el("ai-panel").hidden = !el("ai-panel").hidden;};
el("save-ai-keys").onclick = e => withState(e.currentTarget, saveAIKeys);
el("save").onclick = e => withState(e.currentTarget, async () => {dirty = true; try{await save(); return true;}catch{return false;}});
el("export-pdf").onclick = e => withState(e.currentTarget, () => exportFile("pdf"));
el("export-front").onclick = e => withState(e.currentTarget, () => exportFile("front_png"));
el("export-back").onclick = e => withState(e.currentTarget, () => exportFile("back_png"));
for(const kind of ["photo","signature"]){
  el(`${kind}-replace`).onclick = () => overrides[kind] ? clearOverride(kind) : el(`${kind}-upload`).click();
  el(`${kind}-upload`).addEventListener("change", e => {if(e.target.files[0]) setOverride(kind, e.target.files[0]); e.target.value = "";});
}
setInterval(() => api("/api/heartbeat", {}).catch(() => status("Connection lost — reopen the application")), 2000);
