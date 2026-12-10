# claude-skills

A plugin marketplace for [Claude Code](https://claude.ai/code) — technical documentation, architecture diagrams, and engineering workflows.

---

## Available Plugins

| Plugin | Description |
|--------|-------------|
| [`arch-diagram`](./plugins/arch-diagram/) | Generate technical architecture diagrams as SVG + PNG (pipeline flows, swimlanes, system diagrams) |
| [`screenshot`](./plugins/screenshot/) | Capture full-page screenshots of any public URL using Playwright headless Chromium — no API key required |
| [`generate-eval-dataset`](./plugins/generate-eval-dataset/) | Build grounded evaluation datasets for RAG bots and tool-calling agents: folder survey, easy/medium/hard and trap questions, fact checking, Excel output and a scored Word report |
| [`local-qa-stack`](./plugins/local-qa-stack/) | Run a whole application locally with docker compose (real services, fakes for login, mail and storage) to test it end to end before deploying, with a read-only status script and an honest proven-locally vs check-on-staging verdict |

---

## Installation

### Step 1 — Add the marketplace

```
/plugin marketplace add sawallesalfo/claude-skills
```

### Step 2 — Install a plugin

```
/plugin install arch-diagram@sawallesalfo-claude-skills
```

### Step 3 — Reload plugins

```
/reload-plugins
```

That's it. Once installed, just describe what you want — Claude will use the skill automatically:
> *"Create an architecture diagram for our data pipeline"*
> *"Draw a swimlane diagram showing the user authentication flow"*

### Alternative — Copy skill manually

If you prefer not to use the marketplace, copy the skill directly:

```bash
# Into your project (shared with team)
mkdir -p .claude/skills
cp -r plugins/arch-diagram/skills/arch-diagram .claude/skills/arch-diagram

# Or globally (personal, all projects)
mkdir -p ~/.claude/skills
cp -r plugins/arch-diagram/skills/arch-diagram ~/.claude/skills/arch-diagram
```

---

## How It Works

Each plugin contains a `SKILL.md` file that Claude reads when the task matches its description. Plugins can also include:

- `references/` — documentation loaded into context as needed
- `scripts/` — reusable scripts Claude can run
- `assets/` — templates, examples, fonts

```
plugins/
└── arch-diagram/
    ├── .claude-plugin/
    │   └── plugin.json          <- plugin manifest
    ├── skills/
    │   └── arch-diagram/
    │       └── SKILL.md         <- instructions + metadata
    ├── references/
    │   └── branding.md          <- company color palettes
    ├── scripts/
    │   └── svg_to_png.py        <- SVG -> PNG conversion
    └── assets/
        ├── example.svg
        └── example.png
```

See the [Agent Skills spec](https://agentskills.io) and [Anthropic's documentation](https://support.claude.com/en/articles/12512176-what-are-skills) for more details.

---

## Usage Examples

### Screenshot

After installing `screenshot`, ask Claude:

> *"Take a screenshot of https://github.com/sawallesalfo"*

Claude will capture the page with Playwright and save it as a PNG:

![Screenshot example](./plugins/screenshot/example.png)

### Architecture Diagram

After installing `arch-diagram`, ask Claude:

> *"Draw a 3-lane swimlane diagram for our document ingestion pipeline: sources -> processing -> storage. Use the green & gold palette from branding.md."*

Claude will generate an SVG, export a 2x PNG, and report both paths.

### Evaluation Dataset

After installing `generate-eval-dataset`, ask Claude:

> *"Generate 40 eval questions for our support bot from the documents in ./docs, a third of them trap questions, and survey the folder first to see which pages are tables or diagrams."*

Claude surveys the folder (page images and layout patterns), writes easy, medium and hard questions with reference answers, checks every supporting phrase against the source text, and builds an Excel workbook. For agents it adds expected tool calls and refusal cases. Once the bot has been tested and scored, it can also write a Word report with a scorecard, blockers and recommendations. A fictional end-to-end example is in [`plugins/generate-eval-dataset/examples/acme-store`](./plugins/generate-eval-dataset/examples/acme-store/).

Scripts need `pip install openpyxl pymupdf python-docx`.

### Local QA Stack

After installing `local-qa-stack`, ask Claude:

> *"Set up a local QA environment for this project so I can test everything end to end before we deploy. The login provider and the mail server must be fakes."*

Claude first looks for an existing `qa-local/` folder and reuses it. If there is none, it inventories the services, datastores and external dependencies, picks a fake for each external one (a local identity server or token issuer that signs like the real one, Mailpit for mail, the vendor emulator for object storage), and builds from the deployment Dockerfile with the real migrations. It never resets the data on its own initiative, and it ends with two lists: what the run proved, and what can only be checked on staging.

`scripts/status.sh` is read-only. It shows containers with state, health, restart count and image age, flags a container running an older image than its tag or restarting in a loop, tells who holds each port, and probes URLs. It needs Docker, `lsof` and `curl`.

---

## Contributing

Plugins are plain Markdown — no build step, no dependencies. To add a plugin:

1. Create a folder under `plugins/your-plugin-name/`
2. Add `.claude-plugin/plugin.json` and `skills/your-skill-name/SKILL.md`
3. Register it in `.claude-plugin/marketplace.json`
4. Open a PR

---

## License

MIT — see [LICENSE](./LICENSE).
