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
    last_taken: String, // null: not asked
    photos: [mongoose.ObjectId],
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

// Pictures of the pack, kept apart from the record so that the list of records stays fast
const Photo = mongoose.model("Photo", new mongoose.Schema({ patient: { type: mongoose.ObjectId, index: true }, data: Buffer }));
const PHOTOS_EACH = 3;
const PHOTOS_ALL = 12;
const PHOTO_BYTES = 2 * 1024 * 1024;

// Takes the pictures out of a new record and puts their ids in
function takePhotos(body, patient) {
  const photos = [];
  const refuse = (message) => { throw Object.assign(new Error(message), { name: "PhotoError" }); };
  if (!Array.isArray(body.medications)) return { body, photos };
  const medications = body.medications.map((medicine) => {
    const list = medicine?.photos ?? [];
    if (!Array.isArray(list) || list.length > PHOTOS_EACH) refuse(`A medicine can have ${PHOTOS_EACH} photos.`);
    const ids = list.map((text) => {
      const data = Buffer.from(typeof text === "string" ? text : "", "base64");
      if (data.length > PHOTO_BYTES) refuse("A photo is too large. Use a smaller one.");
      if (data.subarray(0, 3).toString("hex") !== "ffd8ff") refuse("A photo could not be read. Remove it and add it again.");
      photos.push(new Photo({ patient, data }));
      return photos.at(-1)._id;
    });
    return { ...medicine, photos: ids };
  });
  if (photos.length > PHOTOS_ALL) refuse(`A record can have ${PHOTOS_ALL} photos.`);
  return { body: { ...body, medications }, photos };
}

const app = express();
app.use(cors({ origin: [/^http:\/\/(localhost|127\.0\.0\.1):\d+$/] }));
app.use(express.json({ limit: "35mb" })); // room for 12 photos

app.get("/health", (req, res) => res.json({ status: "ok" }));

app.post("/api/patients", async (req, res) => {
  const id = new mongoose.Types.ObjectId();
  const { body, photos } = takePhotos(req.body ?? {}, id);
  const patient = new Patient({ ...body, _id: id });
  await patient.validate();
  try {
    await Photo.insertMany(photos);
    await patient.save();
  } catch (err) {
    await Photo.deleteMany({ patient: id }); // no photo stays without its record
    throw err;
  }
  res.status(201).json(patient);
});

app.get("/api/patients", async (req, res) => {
  res.json(await Patient.find().sort({ createdAt: -1 }));
});

app.delete("/api/patients/:id", async (req, res) => {
  await Photo.deleteMany({ patient: req.params.id }); // first, so that a failure never leaves photos behind
  const deleted = await Patient.findByIdAndDelete(req.params.id);
  res.status(deleted ? 204 : 404).end();
});

app.get("/api/photos/:id", async (req, res) => {
  const photo = await Photo.findById(req.params.id);
  if (!photo) return res.status(404).end();
  // no-store: the browser keeps no copy after the record is deleted
  res.set({ "Content-Type": "image/jpeg", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store" }).send(photo.data);
});

app.use((err, req, res, next) => {
  if (err.name === "ValidationError") {
    const message = Object.values(err.errors).at(-1).message;
    return res.status(400).json({ error: message });
  }
  if (err.name === "PhotoError") return res.status(400).json({ error: err.message });
  if (err.type === "entity.too.large") return res.status(413).json({ error: "The record is too large. Remove some photos." });
  if (err.name === "CastError") return res.status(400).json({ error: "Invalid record id." });
  if (err.type === "entity.parse.failed") return res.status(400).json({ error: "Invalid JSON." });
  console.error(err);
  res.status(500).json({ error: "The record could not be saved." });
});

module.exports = app;
