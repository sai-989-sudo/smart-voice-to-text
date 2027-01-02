// npm run demo: starts its own MongoDB, so nothing needs installing. The first run downloads the MongoDB program.
// Records stay on this computer in database/records, which Git ignores.
const fs = require("node:fs");
const path = require("node:path");
const { MongoMemoryServer } = require("mongodb-memory-server");

const dbPath = process.env.RECORDS_DIR || path.join(__dirname, "records");
fs.mkdirSync(dbPath, { recursive: true, mode: 0o700 }); // readable by this user only

// After a crash the last MongoDB needs a moment to let go of the folder. Its process number is in mongod.lock.
async function lastOneStopped() {
  const lock = path.join(dbPath, "mongod.lock");
  const pid = fs.existsSync(lock) ? Number(fs.readFileSync(lock, "utf8")) : 0;
  for (let i = 0; pid && i < 100; i++) {
    try {
      process.kill(pid, 0); // only asks whether it is still running
    } catch {
      return;
    }
    await new Promise((done) => setTimeout(done, 100));
  }
}

lastOneStopped()
  .then(() => MongoMemoryServer.create({ instance: { dbPath, storageEngine: "wiredTiger" } }))
  .then((mongo) => {
    // journal: a record counts as saved only when it is on the disk
    process.env.MONGO_URL = `${mongo.getUri("voice_to_case").split("?")[0]}?journal=true`;
    for (const signal of ["SIGINT", "SIGTERM"]) {
      process.on(signal, () => mongo.stop().finally(() => process.exit(0)));
    }
    console.log(`Records are kept in ${dbPath}`);
    require("./server");
  })
  .catch((err) => {
    console.error(`The database could not start with the records in ${dbPath}: ${err.message}`);
    process.exit(1);
  });
