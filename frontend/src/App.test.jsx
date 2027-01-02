import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App.jsx";
import Facts from "./Facts.jsx";

const reply = (body, status = 200) => ({ ok: status < 400, status, json: async () => body });
const medicine = (name, status, dose = null) => ({ name, status, dose, unit: "mg", frequency: null, duration: null, contains: [] });
const result = {
  transcript: "John Smith has a fever.",
  checks: [
    { code: "allergy_class_conflict", severity: "high", message: "amoxicillin is a penicillin.", evidence: "allergic to penicillin", names: ["amoxicillin"] },
    { code: "possible_mishearing", severity: "high", message: "Not recognised.", evidence: "med form in", status: "current" },
    { code: "retracted", severity: "low", message: "prednisone was taken back.", evidence: "prednisone" },
  ],
  insights: {
    name: "John Smith", age: 45, gender: "male", symptoms: ["fever"], denied_symptoms: [], past_symptoms: ["jaundice"], uncertain_symptoms: ["asthma"], family_history: ["mother: diabetes"],
    medications: [medicine("penicillin", "allergy"), medicine("amoxicillin", "plan", 500)],
  },
};

afterEach(cleanup);

async function dictate(recheck = () => [], heading = "Check these first") {
  const saved = [];
  vi.stubGlobal("fetch", async (url, options) => {
    if (url === "/speech/transcribe") return reply(result);
    if (url === "/speech/check") return reply({ checks: recheck(JSON.parse(options.body).medications) });
    if (options?.method === "POST") saved.push({ _id: "1", ...JSON.parse(options.body) });
    return reply(options?.method === "POST" ? saved[0] : [...saved]);
  });
  render(<App />);
  const file = new File(["x"], "a.wav", { type: "audio/wav" });
  fireEvent.change(screen.getByLabelText(/choose an audio file/i), { target: { files: [file] } });
  await screen.findByText(heading);
  return saved;
}
const click = (name) => fireEvent.click(screen.getAllByRole("button", { name })[0]);
const saveButton = () => screen.getByRole("button", { name: "Save record" });
const addMissing = (name) => {
  fireEvent.change(screen.getByLabelText("Correct medicine name"), { target: { value: name } });
  click("Add it");
};

test("a record is saved only after every risky item is answered", async () => {
  const saved = await dictate();
  fireEvent.change(screen.getByLabelText("Symptoms"), { target: { value: "fever, cough" } });
  expect(saveButton().disabled).toBe(true);
  click("Correct, keep it");
  expect(saveButton().disabled).toBe(true);
  addMissing("metformin");
  expect(saveButton().disabled).toBe(false);
  click("Save record");

  expect(await screen.findByRole("cell", { name: "fever, cough" })).toBeTruthy();
  expect(screen.getByRole("cell", { name: "amoxicillin 500 mg" })).toBeTruthy();
  expect(saved[0].medications.map((m) => [m.name, m.status, m.dose])).toEqual([
    ["penicillin", "allergy", null], ["amoxicillin", "plan", 500], ["metformin", "current", null],
  ]);
  expect(saved[0].checks.map((c) => c.answer)).toEqual(["Correct, kept", "Added metformin", undefined]);
  expect(saved[0]).toMatchObject({
    symptoms: ["fever", "cough"], past_symptoms: ["jaundice"], uncertain_symptoms: ["asthma"], family_history: ["mother: diabetes"],
  });
});

test("a medicine the person typed is checked before saving", async () => {
  const conflict = { code: "allergy_class_conflict", severity: "high", message: "cloxacillin is a penicillin.", names: ["cloxacillin"] };
  const saved = await dictate((rows) => (rows.some((r) => r.name === "cloxacillin") ? [conflict] : []));
  click("Correct, keep it");
  addMissing("cloxacillin");
  click("Save record");
  expect(await screen.findByText(/cloxacillin is a penicillin/)).toBeTruthy();
  expect(saved).toEqual([]);
  expect(saveButton().disabled).toBe(true);
  click("Correct, keep it");
  click("Save record");
  await screen.findByRole("cell", { name: "John Smith" });
  expect(saved[0].checks.at(-1).answer).toBe("Correct, kept");
});

test("removing a medicine answers its question, and undo asks it again", async () => {
  await dictate();
  click("Not a medicine");
  click("Remove amoxicillin");
  expect(screen.getByText(/Removed amoxicillin/)).toBeTruthy();
  expect(screen.queryByDisplayValue("amoxicillin")).toBe(null);
  expect(saveButton().disabled).toBe(false);
  click("Undo");
  expect(screen.getByDisplayValue("amoxicillin")).toBeTruthy();
  expect(saveButton().disabled).toBe(true);
});

test("an added medicine that is removed again must be answered again", async () => {
  await dictate();
  click("Correct, keep it");
  addMissing("metformin");
  click("Remove metformin");
  expect(saveButton().disabled).toBe(true);
});

test("a stopped service gives a readable message", async () => {
  vi.stubGlobal("fetch", async () => { throw new TypeError("refused"); });
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toBe("The database service is not running.");
});

test.each([
  ["med form in 500 mg", 500, "mg"], ["med form in 1,500 mg", 1500, "mg"], ["med form in 0.5 mg", 0.5, "mg"],
  ["med form in 5 to 10 mg", null, ""], ["med form in 5-10 mg", null, ""], ["med form in 2 50 mg", null, ""], ["med form in", null, ""],
])("a close name is chosen with one click and keeps the dose in %s", async (evidence, dose, unit) => {
  const check = result.checks[1];
  result.checks[1] = { ...check, close: ["metformin", "metform"], evidence };
  const saved = await dictate();
  click("Correct, keep it");
  click("It was metformin");
  click("Save record");
  await screen.findByRole("cell", { name: "John Smith" });
  expect(saved[0].medications.at(-1)).toMatchObject({ name: "metformin", status: "current", dose, unit });
  result.checks[1] = check;
});

test("a saved record can be opened to read everything in it", async () => {
  await dictate();
  click("Correct, keep it");
  click("Not a medicine");
  click("Save record");
  expect(await screen.findByText("Saved the record for John Smith.")).toBeTruthy();
  expect(screen.queryByText("mother: diabetes")).toBe(null);
  click("John Smith");
  for (const text of ["jaundice", "asthma", "mother: diabetes", "Prescribed: amoxicillin 500 mg", "John Smith has a fever.", "Correct, kept"]) {
    expect(screen.getByText(text)).toBeTruthy();
  }
});

test("a record that is not saved is replaced only after asking", async () => {
  await dictate();
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Edited" } });
  const confirm = vi.fn(() => false);
  vi.stubGlobal("confirm", confirm);
  fireEvent.change(screen.getByLabelText(/choose an audio file/i), { target: { files: [new File(["y"], "b.wav")] } });
  click("Use the sample");
  click("Start recording");
  expect(confirm).toHaveBeenCalledTimes(3);
  expect(screen.getByDisplayValue("Edited")).toBeTruthy();
});

test("recording starts and stops only with its own button", async () => {
  vi.stubGlobal("fetch", async () => reply([]));
  const getUserMedia = vi.fn(async () => ({ getTracks: () => [] }));
  const stop = vi.fn();
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  vi.stubGlobal("MediaRecorder", class { start() {} stop() { stop(); } });
  render(<App />);
  await screen.findByText("No records saved yet.");
  expect(screen.getByRole("button", { name: "Stop" }).disabled).toBe(true);
  expect(getUserMedia).not.toHaveBeenCalled();
  click("Start recording");
  click("Start recording"); // a double click opens one microphone
  const stopButton = await screen.findByRole("button", { name: /Stop \(/ });
  click("Start recording"); // and a late second click does not stop it
  expect(getUserMedia).toHaveBeenCalledTimes(1);
  expect(stop).not.toHaveBeenCalled();
  expect(screen.getByText("The microphone is on.")).toBeTruthy();
  fireEvent.click(stopButton);
  expect(stop).toHaveBeenCalledTimes(1);
});

test("a heard name must be confirmed or corrected, and bad sound is shown first", async () => {
  const before = result.checks;
  result.checks = [{ code: "sound_problem", severity: "low", message: "There is a lot of background noise." },
    { code: "name_check", severity: "high", message: 'Is the patient\'s name "John Smith"?' }];
  const saved = await dictate();
  expect(screen.getByText("There is a lot of background noise.")).toBeTruthy();
  expect(saveButton().disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Jon Smyth" } });
  expect(screen.getByText(/Changed to Jon Smyth/)).toBeTruthy();
  click("Undo");
  expect(saveButton().disabled).toBe(true);
  click("Name is correct");
  click("Save record");
  await screen.findByText("Saved the record for John Smith.");
  expect(saved[0].checks.map((c) => c.answer)).toEqual([undefined, "Name is correct"]);
  result.checks = before;
});

test("what was not said is asked, and is saved as an answer or as not asked", async () => {
  const before = { ...result };
  result.checks = [{ code: "allergy_check", severity: "high", message: "No allergy was recorded." }];
  result.insights = { ...before.insights, medications: [medicine("fevermed", "current")], background: [], family_history: [] };
  result.questions = [{ topic: "Since when", question: "How long?" }, { topic: "Family history", question: "Any family illness?", field: "family_history" }];
  const saved = await dictate();
  expect(saveButton().disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Allergic to"), { target: { value: "penicillin" } });
  click("Add allergy");
  expect(saveButton().disabled).toBe(false);
  fireEvent.change(screen.getByLabelText("What happened"), { target: { value: "rash" } });
  expect(screen.getByPlaceholderText("Not mentioned yet")).toBeTruthy();
  click("Undo");
  expect(saveButton().disabled).toBe(true);
  click("Asked: none known");
  fireEvent.change(screen.getByLabelText("How long?"), { target: { value: "3 days" } });
  fireEvent.change(screen.getByLabelText("How is it known"), { target: { value: "seen" } });
  click("Save record");
  await screen.findByRole("cell", { name: "None known, asked" });
  expect(saved[0].background).toEqual([
    { topic: "Allergies", answer: "None known, asked" }, { topic: "Since when", answer: "3 days" }, { topic: "Family history", answer: null },
  ]);
  click("John Smith");
  expect(screen.getByText("Not asked")).toBeTruthy();
  expect(saved[0].medications.map((m) => [m.name, m.source])).toEqual([["fevermed", "seen"]]);
  Object.assign(result, before, { questions: undefined });
});

test("an allergy nobody asked about is never shown as none", async () => {
  const before = { ...result };
  result.checks = [{ code: "allergy_check", severity: "high", message: "No allergy was recorded." }];
  result.insights = { ...before.insights, medications: [], background: [] };
  await dictate();
  click("Not asked");
  click("Save record");
  expect(await screen.findByRole("cell", { name: "Not asked" })).toBeTruthy();
  Object.assign(result, before);
});

test("the words behind a question are marked in the transcript", async () => {
  const before = { ...result };
  result.transcript = "He is allergic to penicillin. Start amoxicillin for fever, not feverish.";
  result.checks = [{ ...before.checks[0], evidence: "allergic to penicillin / amoxicillin" }];
  const { container } = (await dictate(), { container: document.body });
  const marked = (kind) => [...container.querySelectorAll(`.transcript mark.${kind}`)].map((m) => m.textContent);
  expect(marked("medicine")).toEqual(["penicillin", "amoxicillin"]);
  expect(marked("symptom")).toEqual(["fever"]);
  click("Show the words");
  expect(marked("shown").join("|")).toBe("allergic to |penicillin|amoxicillin");
  expect(container.querySelector(".transcript").textContent).toBe(result.transcript);
  Object.assign(result, before);
});

test("the old record goes only when a new recording has really started", async () => {
  await dictate();
  vi.stubGlobal("confirm", () => true);
  const getUserMedia = vi.fn().mockRejectedValueOnce(new Error("no microphone")).mockResolvedValue({ getTracks: () => [] });
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  vi.stubGlobal("MediaRecorder", class { start() {} });
  click("Start recording");
  await screen.findByText(/microphone could not be used/);
  expect(screen.getByDisplayValue("John Smith")).toBeTruthy();
  click("Start recording");
  await screen.findByRole("button", { name: /Stop \(/ });
  expect(screen.queryByDisplayValue("John Smith")).toBe(null);
});

test("no known allergies is shown before saving, and never beside an allergy", async () => {
  const before = { ...result };
  result.checks = [{ code: "no_allergy", severity: "low", message: "Saved as: no known allergies.", evidence: "no allergies" }];
  result.insights = { ...before.insights, medications: [medicine("penicillin", "plan")] };
  const saved = await dictate(undefined, "Also noted");
  expect(screen.getByText(/Saved as: no known allergies/)).toBeTruthy();
  click("Save record");
  await screen.findByRole("cell", { name: "None known" });
  cleanup();
  const again = await dictate(undefined, "Also noted");
  fireEvent.change(screen.getByLabelText("Status"), { target: { value: "allergy" } });
  click("Save record");
  await screen.findByText("Saved the record for John Smith.");
  expect([saved[0].background.length, again[0].background]).toEqual([1, []]);
  Object.assign(result, before);
});

test("the next patient starts at the first step", async () => {
  await dictate();
  click("Correct, keep it");
  click("Not a medicine");
  click("Save record");
  await screen.findByText("Saved the record for John Smith.");
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) } });
  vi.stubGlobal("MediaRecorder", class { start() {} });
  click("Start recording");
  await screen.findByRole("button", { name: /Stop \(/ });
  expect(screen.queryByText("Saved the record for John Smith.")).toBe(null);
  expect(screen.getByText("Speak").getAttribute("aria-current")).toBe("step");
});

test("photos and last taken are saved with their medicine, and shown in the saved record", async () => {
  const before = { ...result };
  result.checks = [];
  result.insights = { ...before.insights, medications: [medicine("metformin", "current", 500), medicine("telma", "current", 40)] };
  vi.stubGlobal("createImageBitmap", async (file) => {
    if (file.name.endsWith(".heic")) throw new Error("cannot read");
    return { width: 3200, height: 1600, name: file.name, close() {} };
  });
  const sizes = [];
  let drawn;
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ fillRect() {}, drawImage: (picture, x, y, ...size) => { drawn = picture.name; sizes.push(size); } });
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation(() => `data:image/jpeg;base64,${drawn}`);
  const sent = [];
  const saved = await dictate((medications) => { sent.push(...medications); return []; }, "What was heard");
  const add = (name, ...files) => fireEvent.change(screen.getByLabelText(`Add photo of ${name}`), { target: { files: files.map((f) => new File(["x"], f)) } });

  add("metformin", "front.jpg", "back.jpg", "phone.heic");
  expect(saveButton().disabled).toBe(true); // a save now would lose the photos
  expect(await screen.findByText(/phone.heic could not be opened/)).toBeTruthy();
  add("telma", "t.jpg");
  await screen.findByAltText("Photo 1 of telma");
  click("Remove photo 2 of metformin");
  add("metformin", "a.jpg", "b.jpg", "c.jpg");
  expect(await screen.findByText(/Only 2 more could be added/)).toBeTruthy();
  expect(screen.queryByLabelText("Add photo of metformin")).toBe(null);
  click("Remove telma");
  fireEvent.change(screen.getByLabelText("Last taken"), { target: { value: "this morning" } });
  click("Save record");
  await screen.findByText("Saved the record for John Smith.");
  expect(saved[0].medications.map((m) => [m.name, m.last_taken, m.photos])).toEqual([["metformin", "this morning", ["front.jpg", "a.jpg", "b.jpg"]]]);
  expect(sizes[0]).toEqual([1600, 800]);
  expect(sent[0].photos).toBe(undefined); // the medicine check needs no pictures
  click("John Smith");
  expect(screen.getByAltText("Photo 1 of metformin").getAttribute("src")).toBe("/api/photos/front.jpg");
  expect(screen.getByText(/last taken: this morning/)).toBeTruthy();
  vi.restoreAllMocks();
  Object.assign(result, before);
});

test("facts show the label's words, and say when something is missing or not certain", async () => {
  const facts = (sections) => ({ us_name: "acetaminophen", route: "oral", date: "2026-12-22", url: "https://dailymed.nlm.nih.gov/x", sections });
  const answers = {
    dolo: { name: "dolo", brand: true, unsure: false, incomplete: false, ingredients: [{ name: "paracetamol", facts: facts({ Pregnancy: "Ask.", "Serious warning": "Liver.", Warnings: "w".repeat(900), "What it is for": "Fever.", "Who must not take it": "n".repeat(900) }) }] },
    telma: { name: "telma", brand: true, unsure: true, incomplete: true, ingredients: [{ name: "amlodipine", facts: null }, { name: "telmisartan", facts: null }] },
    zzz: { name: "zzz", brand: false, unsure: false, incomplete: false, ingredients: [] },
  };
  vi.stubGlobal("fetch", async (url) => reply(answers[new URLSearchParams(url.split("?")[1]).get("name")] ?? { error: "no" }, url.includes("bad") ? 500 : 200));
  render(<>{["dolo", "telma", "zzz", "bad"].map((name) => <Facts key={name} name={name} />)}</>);
  click("Facts about dolo");
  expect(await screen.findByText(/called acetaminophen in the US/)).toBeTruthy();
  expect(screen.getByText("Fever.").closest("details").open).toBe(true);
  const long = screen.getByText("w".repeat(900)); // whole, but closed at first
  expect(long.closest("details").open).toBe(false);
  expect(screen.getByText("n".repeat(900)).closest("details").open).toBe(true);
  const card = document.querySelector(".facts").textContent; // the server sends the parts in any order
  const order = ["Serious warning", "What it is for", "Who must not take it", "Warnings", "Pregnancy"].map((part) => card.indexOf(part));
  expect(order).toEqual([...order].sort((a, b) => a - b));
  expect(screen.getByText(/no separate part called: Other medicines\./)).toBeTruthy();
  expect(screen.getByText(/taken by mouth, 22 December 2026/)).toBeTruthy();
  click("Facts about telma");
  expect(await screen.findByText(/This list may not be complete/)).toBeTruthy();
  expect(screen.getByText(/No trusted information found for telmisartan/)).toBeTruthy();
  click("Facts about zzz");
  expect(await screen.findByText(/No trusted information found for zzz/)).toBeTruthy();
  click("Facts about bad");
  expect((await screen.findByRole("alert")).textContent).toBe("no");
});
