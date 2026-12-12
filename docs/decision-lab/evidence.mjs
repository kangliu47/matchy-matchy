// Each token belongs to the same fictional one-token-per-person registry.
export const evidenceVersion = "contacts/1";
function pair(id, names, tokens, mailbox, alias = "") {
  return { id, names, tokens, mail: mailbox.map(value => value ? value + "@folio.example" : ""), alias };
}
export const pairs = [
  pair("01", ["Rowan Vale","Rowan Vale"], ["F-17","F-42"], ["",""]),
  pair("02", ["Mira Quill","Miri Quill"], ["",""], ["mira","mira"], "Miri Quill is a documented alias of Mira Quill."),
  pair("03", ["Sol Wren","S. Wren"], ["",""], ["",""]),
  pair("04", ["Pax Lark","Pax Lark"], ["F-12","F-12"], ["",""]),
  pair("05", ["Ira Reed","Ira Reed"], ["",""], ["ira.a","ira.b"]),
  pair("06", ["Kit Vell","Kit Vell"], ["F-18","F-19"], ["kit","kit"]),
  pair("07", ["Rue Fen","Rue Fen"], ["",""], ["rue","rue"]),
  pair("08", ["Teo Winn","T. Winn"], ["F-23","F-23"], ["",""]),
  pair("09", ["Ari Loam","Ari Loam"], ["F-25","F-29"], ["",""]),
  pair("10", ["Wyn Mere","W. Mere"], ["",""], ["wyn",""]),
  pair("11", ["Ren Pike","Ren Pike"], ["F-31","F-31"], ["ren","ren"]),
  { ...pair("12", ["Nell Rill","Nell Rill"], ["",""], ["nell","nell"]), history: "Directory audit confirms the mailbox passed between two distinct holders." }
];
