import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync,existsSync} from "node:fs";
import {pairs} from "../docs/decision-lab/evidence.mjs";
import {anchors} from "../docs/decision-lab/anchors.mjs";
import {review,route,summarize} from "../docs/decision-lab/policy.mjs";

test("collision, documented alias and sparse evidence",()=>{
  for (const profile of ["rules","strict","permissive"]) {
    assert.equal(review(pairs[0],profile).decision,"different");
    assert.equal(review(pairs[5],profile).decision,"different");
    assert.equal(review(pairs[2],profile).decision,"abstain");
  }
  assert.equal(route(pairs[1],"rules").decision,"same");
  assert.equal(route(pairs[1],"panel").decision,"queue");
  assert.equal(route(pairs[2],"panel").decision,"queue");
});

test("decision functions consume only visible evidence and preserve inputs",()=>{
  const before=structuredClone(pairs);
  const fields=new Set(["tokens","names","mail","alias","history"]);
  for (const pair of pairs) {
    const guarded=new Proxy(pair,{get(target,key){
      assert.ok(fields.has(key));
      return target[key];
    }});
    for (const policy of ["rules","panel"]) route(guarded,policy);
  }
  assert.deepEqual(pairs,before);
  const source=readFileSync(new URL("../docs/decision-lab/policy.mjs",import.meta.url),"utf8");
  assert.doesNotMatch(source,/^import/m);
});

test("paired policy counts and eligible denominators",()=>{
  assert.deepEqual(Object.keys(anchors).sort(),pairs.map(p=>p.id));
  const counts={all:12,positive:5,negative:4,missed:0};
  assert.deepEqual(summarize(pairs,anchors,"rules"),{...counts,covered:9,queue:3,falseSame:1,deferredSame:0,abstentions:3,reviews:12});
  assert.deepEqual(summarize(pairs,anchors,"panel"),{...counts,covered:6,queue:6,falseSame:0,deferredSame:2,abstentions:11,reviews:36});
});

test("both diagram links resolve to diagrams and tour links to lab",()=>{
  const docs=new URL("../docs/",import.meta.url);
  const read=file=>readFileSync(new URL(file,docs),"utf8");
  const links=[...read("experiment.md").matchAll(/\(model\.md#([a-z-]+)\)/g)].map(m=>m[1]);
  assert.deepEqual(links,["data-boundaries","learning-loop"]);
  for (const anchor of links) {
    const section=read("model.md").split(/^## /m).find(s=>s.split("\n")[0].toLowerCase().replaceAll(" ","-")===anchor);
    assert.match(section,/```mermaid\nflowchart TD/);
  }
  assert.match(read("index.html"),/href="\.\/decision-lab\/"/);
  assert.ok(existsSync(new URL("decision-lab/index.html",docs)));
});
