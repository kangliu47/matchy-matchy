import {pairs,evidenceVersion} from "./evidence.mjs";
import {anchors,anchorVersion} from "./anchors.mjs";
import {review,route,summarize} from "./policy.mjs";

const lab = document.querySelector("#lab");
const choices = ["Same person","Different people","Insufficient evidence"];
const labels = {same:choices[0],different:choices[1],abstain:"Abstain",queue:"Steward review queue"};
const profiles = [["rules","Rule baseline"],["strict","Strict"],["permissive","Permissive"]];
let index = 0, choice = null, revealed = false;
const row = (key,values) => '<tr><th scope="row">'+key+'</th>'+values.map(v=>'<td>'+(v || "Unavailable")+'</td>').join("")+'</tr>';
function draw() {
  const pair = pairs[index];
  lab.innerHTML = `<p class="meta">FICTIONAL PAIR · ${index+1} OF 3</p><h1>One person or two?</h1>
  <div class="sheet"><table aria-label="Visible pair evidence"><thead><tr><th>Evidence</th><th>Record A</th><th>Record B</th></tr></thead><tbody>
  ${row("Name",pair.names)}${row("Mail",pair.mail)}${row("Verified ID",pair.tokens)}</tbody></table>
  ${pair.alias ? '<p><b>Alias</b> · '+pair.alias+'</p>' : ""}
  <p class="meta">Each verified ID identifies one person in the same fictional registry.</p></div>
  <div id="answer"></div><button class="go" id="advance"></button>`;
  const answer = lab.querySelector("#answer");
  const next = lab.querySelector("#advance");
  if (revealed) {
    const routed = route(pair,"panel");
    answer.innerHTML = `<p>Your proposal · <b>${choices[choice]}</b></p>` + profiles.map(([key,title])=>{
      const output = review(pair,key);
      return `<p class="review"><b>${title}</b> ${key === "rules" ? "" : "<small>Simulated</small>"} · ${labels[output.decision]} — ${output.reason}</p>`;
    }).join("") + `<p class="note"><b>${labels[routed.decision]}</b> · ${routed.reason} ${routed.decision === "queue" ? "Pending steward adjudication." : ""}</p>`;
    next.textContent = index === 2 ? "Run the 12-pair replay ↵" : "Next pair ↵";
    next.focus();
  } else {
    answer.innerHTML = '<h2>Your proposal</h2><div class="choices">'+choices.map((s,i)=>`<button data-choice="${i}" aria-pressed="false">${i+1} · ${s}</button>`).join("")+'</div>';
    next.textContent = "Compare reviewers ↵";
    next.disabled = true;
    answer.querySelectorAll("button").forEach((b,i)=>b.onclick=()=>select(i));
  }
  next.onclick = advance;
}
function select(i) {
  choice = i;
  lab.querySelectorAll("[data-choice]").forEach((b,j)=>b.setAttribute("aria-pressed",String(j===i)));
  lab.querySelector("#advance").disabled = false;
  lab.querySelector("#advance").focus();
}
function advance() {
  if (choice === null) return;
  if (revealed) { index++; choice=null; }
  revealed = !revealed;
  if (index === 3) return results();
  draw();
  if (!revealed) lab.querySelector("[data-choice]").focus();
}
function results() {
  const rules = summarize(pairs,anchors,"rules"), panel = summarize(pairs,anchors,"panel");
  const metric = (name,key,den) => row(name,[rules,panel].map(s=>s[key]+" / "+s[den]));
  lab.innerHTML = `<p class="meta">REPLAY · ${evidenceVersion} · ${anchorVersion}</p><h1>Where did the pairs go?</h1>
  <p>The alias pair moves from a same-person proposal to the queue because the strict reviewer requires verified IDs.</p>
  <div class="sheet"><table aria-label="Policy replay results"><thead><tr><th>Count / eligible</th><th>Rules only</th><th>Disagreement to steward</th></tr></thead><tbody>
  ${metric("Proposal coverage","covered","all")}${metric("Queue","queue","all")}${metric("Reviewer abstentions","abstentions","reviews")}${metric("False same","falseSame","negative")}${metric("Missed matches","missed","positive")}${metric("Deferred matches","deferredSame","positive")}</tbody></table></div>
  <p>Errors use answerable identity anchors. A missed match is an explicit different-person proposal on a true match. Sparse evidence can justify deferral.</p>
  <details><summary>Inspect the paired replay</summary><table><thead><tr><th>Pair</th><th>Rules only</th><th>With panel</th></tr></thead><tbody>${pairs.map(p=>row(p.id,[labels[route(p,"rules").decision],labels[route(p,"panel").decision]])).join("")}</tbody></table>
  <p>Pair 12 exposes a blind spot. ${pairs[11].history} The baseline checks mailbox and name, so it proposes a false match.</p></details>
  <p class="note">Both reviewer profiles are simulated. No model API ran. These fixtures demonstrate routing. They cannot establish model accuracy, generalization, human usability or review time. Your choices stay in memory and are never scored.</p>
  <button id="restart">Try again</button>`;
  lab.querySelector("#restart").onclick=()=>{index=0; choice=null; revealed=false; draw(); lab.querySelector("[data-choice]").focus();};
  const heading=lab.querySelector("h1");
  heading.tabIndex=-1;
  heading.focus();
}
document.addEventListener("keydown",event=>{
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey || index===3) return;
  if (!revealed && ["1","2","3"].includes(event.key)) {
    event.preventDefault(); select(Number(event.key)-1);
  }
});
draw();
