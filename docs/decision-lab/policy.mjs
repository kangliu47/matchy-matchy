const match = ([a,b]) => Boolean(a && b && a === b);
const result = (decision, reason) => ({decision, reason});
export function review(pair, profile = "rules") {
  if (pair.tokens.every(Boolean)) {
    return match(pair.tokens)
      ? result("same","Both verified registry IDs match [ID].")
      : result("different","Verified registry IDs belong to distinct people [ID].");
  }
  if (profile !== "strict" && match(pair.mail) && (match(pair.names) || pair.alias)) {
    return result("same",pair.alias ? "Mailbox and documented alias agree [Mail, Alias]." : "Mailbox and exact name agree [Mail, Name].");
  }
  if (profile === "permissive" && match(pair.names)) return result("same","This profile accepts the exact name alone [Name].");
  return result("abstain",profile === "strict" ? "Two verified identifiers are required [ID]." : "Names lack sufficient corroboration [Name, Mail, ID].");
}
export function route(pair, policy) {
  const profiles = policy === "rules" ? ["rules"] : ["rules","strict","permissive"];
  const outputs = profiles.map(profile => review(pair, profile).decision);
  if (outputs.every(x => x === "abstain")) return result("queue","All participating reviewers abstained.");
  if (outputs.some(x => x !== outputs[0])) return result("queue","Reviewers differ on what this evidence supports.");
  return result(outputs[0],"Decisive proposal for a steward. Agreement never authorizes a merge.");
}
export function summarize(pairs, anchors, policy) {
  const totals = {all:pairs.length, covered:0, queue:0, negative:0, positive:0, falseSame:0, missed:0, deferredSame:0, abstentions:0, reviews:0};
  for (const pair of pairs) {
    const {decision} = route(pair,policy);
    const profiles = policy === "rules" ? ["rules"] : ["rules","strict","permissive"];
    totals.reviews += profiles.length;
    totals.abstentions += profiles.filter(p => review(pair,p).decision === "abstain").length;
    totals[decision === "queue" ? "queue" : "covered"]++;
    const anchor = anchors[pair.id];
    if (!anchor.sufficient) continue;
    if (anchor.identity === "different") {
      totals.negative++;
      if (decision === "same") totals.falseSame++;
    } else {
      totals.positive++;
      if (decision === "different") totals.missed++;
      if (decision === "queue") totals.deferredSame++;
    }
  }
  return totals;
}
