# Start here

How to set up Voice to Case and work on it.

## 1. Set up once

You need Git, Python 3.10 to 3.14 and Node.js 22.

```bash
git clone https://github.com/sai-989-sudo/smart-voice-to-text.git
cd smart-voice-to-text
./start.sh
```

Wait for `Starting. Open http://localhost:3000`, open that address, and choose **Use the sample**. You should see a
record for John Smith. Press `Ctrl+C` in Terminal to stop.

## 2. Repeat this for every milestone

| Step | What to do |
|---|---|
| Plan | Read the milestone in [ROADMAP.md](ROADMAP.md) and make a branch named after it |
| Fair test | Write the new test cases before the code, as [docs/DATA.md](docs/DATA.md) explains |
| Build | Work in small steps, with a test for each |
| Check | Run every test and score in [README.md](README.md) |
| Try | Use the app with a real voice |
| Review | Look for anything that could put a wrong fact in a record |
| Save | Push, open a pull request, and merge when the checks are green |

## 3. When something goes wrong

| Problem | What to do |
|---|---|
| `Port 3000 is already in use` | Another copy is running. Stop it with `Ctrl+C` in its Terminal window |
| `Please install Python` or `Node.js` | Install the version it names, open a new Terminal window, run `./start.sh` again |
| The microphone does nothing | Allow the microphone for your browser in System Settings, Privacy & Security, or use an audio file |

## 4. Which file is which

| File | Read it to learn |
|---|---|
| [ROADMAP.md](ROADMAP.md) | What to build, in order, and how to know each step is finished |
| [docs/PRODUCT.md](docs/PRODUCT.md) | What the product is, who it is for, and why it is different |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How the parts fit together, with a glossary |
| [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) | What it gets wrong today |
| [docs/DATA.md](docs/DATA.md) | The test data, its licences, and how to test fairly |
| [docs/DECISIONS.md](docs/DECISIONS.md) | What was decided and why |
