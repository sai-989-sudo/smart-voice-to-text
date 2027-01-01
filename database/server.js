// npm start: uses the MongoDB at MONGO_URL (default: a local install).
const mongoose = require("mongoose");
const app = require("./app");

const url = process.env.MONGO_URL || "mongodb://127.0.0.1:27017/voice_to_case";
const port = process.env.PORT || 8080;

mongoose
  .connect(url, { serverSelectionTimeoutMS: 5000 })
  .then(() => app.listen(port, () => console.log(`Database API on http://localhost:${port}`)))
  .catch((err) => {
    console.error(`Could not reach MongoDB (${err.message}). Is it running? For a trial run without installing it, use: npm run demo`);
    process.exit(1);
  });
