// npm run demo: starts a real but temporary MongoDB, so nothing needs installing.
// The first run downloads the MongoDB program. Records are lost when it stops.
const { MongoMemoryServer } = require("mongodb-memory-server");

MongoMemoryServer.create().then((mongo) => {
  process.env.MONGO_URL = mongo.getUri("voice_to_case");
  console.log("Temporary MongoDB started. Records are deleted when you stop it.");
  require("./server");
});
