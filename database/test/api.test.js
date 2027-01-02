const assert = require("node:assert");
const { after, before, test } = require("node:test");
const { MongoMemoryServer } = require("mongodb-memory-server");
const mongoose = require("mongoose");
const app = require("../app");

let base, mongo, server;

before(async () => {
  mongo = await MongoMemoryServer.create();
  await mongoose.connect(mongo.getUri());
  server = app.listen(0);
  base = `http://127.0.0.1:${server.address().port}/api/patients`;
});
after(async () => {
  server.close();
  await mongoose.disconnect();
  await mongo.stop();
});

const post = (body) =>
  fetch(base, { method: "POST", headers: { "Content-Type": "application/json" }, body });

test("saves, lists and deletes a record", async () => {
  const record = { name: "John Smith", age: 45, gender: "male", symptoms: ["fever", "cough"],
    past_symptoms: ["jaundice"], uncertain_symptoms: ["asthma"], family_history: ["mother: diabetes"],
    medications: [{ name: "amoxicillin", dose: 500, unit: "mg", frequency: "twice daily", status: "plan" },
      { name: "penicillin", status: "allergy", source: "told", reaction: "rash" }],
    background: [{ topic: "Family", answer: null }, { topic: "Since when", answer: "3 days" }],
    checks: [{ code: "allergy_class_conflict", severity: "high", message: "m", evidence: "e", answer: "Kept" }] };
  const saved = await (await post(JSON.stringify(record))).json();
  const list = await (await fetch(base)).json();
  assert.equal(list[0]._id, saved._id);
  assert.deepEqual(list[0].symptoms, ["fever", "cough"]);
  assert.deepEqual([list[0].past_symptoms, list[0].uncertain_symptoms, list[0].family_history], [["jaundice"], ["asthma"], ["mother: diabetes"]]);
  assert.equal(list[0].medications[0].dose, 500);
  assert.deepEqual([list[0].medications[1].source, list[0].medications[1].reaction], ["told", "rash"]);
  assert.deepEqual(list[0].background, record.background);
  assert.equal(list[0].checks[0].answer, "Kept");
  assert.equal((await fetch(`${base}/${saved._id}`, { method: "DELETE" })).status, 204);
  assert.equal((await (await fetch(base)).json()).length, 0);
});

test("a high-risk item must be answered before saving", async () => {
  const res = await post(JSON.stringify({ name: "A", checks: [{ severity: "high", message: "m" }] }));
  assert.equal(res.status, 400);
  assert.match((await res.json()).error, /Check these first/);
});

test("rejects bad input with a clear message", async () => {
  for (const body of ['{"age": 40}', '{"name": "A", "age": 400}', "{broken",
    '{"name": "A", "checks": [{"message": "no severity"}]}',
    '{"name": "A", "medications": [{"name": "x", "status": "maybe"}]}']) {
    const res = await post(body);
    assert.equal(res.status, 400);
    assert.ok((await res.json()).error);
  }
  assert.equal((await fetch(`${base}/nope`, { method: "DELETE" })).status, 400);
});

test("saves a very long dictation", async () => {
  const res = await post(JSON.stringify({ name: "Long", transcript: "word ".repeat(30000) }));
  assert.equal(res.status, 201);
  await fetch(`${base}/${(await res.json())._id}`, { method: "DELETE" });
});

test("a record saved before new fields were added still opens", async () => {
  await mongoose.connection.collection("patients").insertOne({ name: "Old", medications: [{ name: "aspirin", status: "current" }] });
  const [old] = await (await fetch(base)).json();
  assert.deepEqual([old.name, old.background, old.medications[0].source], ["Old", [], null]);
  await fetch(`${base}/${old._id}`, { method: "DELETE" });
});
