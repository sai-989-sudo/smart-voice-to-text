// REST API that stores patient records in MongoDB.
const cors = require("cors");
const express = require("express");
const mongoose = require("mongoose");

const STATUSES = [
  "plan", "current", "stopped", "historical", "retracted", "allergy", "negated", "hypothetical", "family", "mentioned",
];

const medication = new mongoose.Schema(
  {
    name: { type: String, required: [true, "Every medicine needs a name."], trim: true },
    dose: { type: Number, min: 0, default: null },
    unit: String,
    frequency: String,
    duration: String,
    source: { type: String, enum: ["told", "seen", "records", null], default: null }, // how the person knows it
    reaction: String, // what an allergy did
    status: { type: String, enum: STATUSES, required: [true, "Every medicine needs a status."] },
  },
  { _id: false }
);

// What the person was asked to check, and what they answered
const check = new mongoose.Schema(
  {
    code: String,
    severity: { type: String, enum: ["high", "medium", "low"], required: true },
    message: String,
    evidence: String,
    answer: {
      type: String,
      trim: true,
      required: [function () { return this.severity === "high"; }, "Answer every item under Check these first."],
    },
  },
  { _id: false }
);

const Patient = mongoose.model(
  "Patient",
  new mongoose.Schema(
    {
      name: { type: String, required: [true, "Name is required."], trim: true },
      age: { type: Number, min: 0, max: 120, default: null },
      gender: { type: String, enum: ["male", "female", "other", null], default: null },
      symptoms: [String],
      denied_symptoms: [String],
      past_symptoms: [String],
      uncertain_symptoms: [String],
      family_history: [String],
      background: [{ _id: false, topic: String, answer: { type: String, default: null } }], // null: not asked
      medications: [medication],
      checks: [check],
      transcript: String,
    },
    { timestamps: true }
  )
);

const app = express();
app.use(cors({ origin: [/^http:\/\/(localhost|127\.0\.0\.1):\d+$/] }));
app.use(express.json({ limit: "2mb" })); // a long dictation is more than the usual 100 KB

app.get("/health", (req, res) => res.json({ status: "ok" }));

app.post("/api/patients", async (req, res) => {
  res.status(201).json(await Patient.create(req.body ?? {}));
});

app.get("/api/patients", async (req, res) => {
  res.json(await Patient.find().sort({ createdAt: -1 }));
});

app.delete("/api/patients/:id", async (req, res) => {
  const deleted = await Patient.findByIdAndDelete(req.params.id);
  res.status(deleted ? 204 : 404).end();
});

app.use((err, req, res, next) => {
  if (err.name === "ValidationError") {
    const message = Object.values(err.errors).at(-1).message;
    return res.status(400).json({ error: message });
  }
  if (err.name === "CastError") return res.status(400).json({ error: "Invalid record id." });
  if (err.type === "entity.parse.failed") return res.status(400).json({ error: "Invalid JSON." });
  console.error(err);
  res.status(500).json({ error: "The record could not be saved." });
});

module.exports = app;
