---
name: local-qa-stack
description: Stand up, operate and reset a local QA stack (docker compose with the real app services, a real database, and fakes for login, mail, storage and third-party APIs) so an application can be tested end to end on the developer's machine before it is deployed. Use this whenever the user wants to run a whole project locally, set up or fix a qa-local folder or a docker compose test environment, fake an auth provider or a mail server for testing, check what is running or which ports are taken, reset the QA data, run an end-to-end pass before a release, or decide what is proven before deploying, even if they never say "QA stack". Not for filing bug reports (that is the qa skill) and not for scoring a chatbot's answers (that is generate-eval-dataset).
---

# Local QA stack

Before deploying, run the whole application on the machine, built the way production is built, with fakes only where the real service cannot or should not be reached. Then say plainly what that run proves and what it does not. The value is the discipline around the stack, not the compose file: Claude can write a compose file unaided, but it will not remember the traps below unless they are written down.

## Principles

1. **Look before you build.** Reuse an existing stack. A second one next to the first creates two truths.
2. **Test what you will deploy.** Same Dockerfile, real migrations, same variable names, the commit to be released.
3. **Fake only what is external, and fake it so that it checks like the real thing.** A login stub that skips token verification tests nothing.
4. **Write down what is fake and what is real.** Results cannot be read without it.
5. **Never reset on your own initiative.** A reset deletes data, possibly someone's manual test.
6. **Conclude honestly.** Label each result with its real evidence level, and end with what is proven locally and what is left for staging.
7. **Reproducible, no secrets.** Anything needed to recreate the stack is versioned. No real token or password in a file.

## 1. Look before you build

Search for an existing stack first: `qa-local/`, `qa/local/`, `docker-compose*.yml`, `compose*.yml`, `Makefile`, `scripts/dev*`. If one exists, read its README and run it as documented. Ask the user only what the repo cannot answer: which commit is being released, and whether someone is in the middle of a manual test right now.

## 2. Inventory (only when there is no stack yet)

List what the project needs, from Dockerfiles, `pom.xml`, `pyproject.toml`, `package.json` and `.env.example` (read variable names, never values):

- services: one per Dockerfile or deployable unit
- datastores: engine and major version as in production
- externals: login or SSO, outgoing mail, object storage, payment, other teams' APIs, an LLM gateway
- ports each part listens on

## 3. Real or fake

| External | Use locally | Why |
|---|---|---|
| Login, SSO (OIDC, JWT) | A local identity server (Keycloak with an imported realm), or a small token issuer that serves the same JWKS route and signs with the same algorithm | The app must verify tokens as in production: same `iss`, `aud`, claims, algorithm |
| Outgoing mail | Mailpit (SMTP 1025, inbox on 8025) | Real SMTP code path, nothing leaves the machine, messages can be read and asserted |
| Cloud object storage | The vendor emulator (Azurite for Azure Blob, MinIO or LocalStack for S3) | Same SDK calls |
| Database | Same engine and major version as production, in a container, with its own database name | Developer data stays intact; migrations run from empty |
| Third-party or other-team API | A small fake service returning fixtures (one file in Python or Node) | Deterministic, and it can simulate errors and slow replies |
| LLM or other paid API | Keep the real one only if it is the single outbound call, and say so in the README; otherwise a stub | Cost and nondeterminism |

Every fake goes under "fake" in the README, every real outbound call under "real".

## 4. Layout and conventions

```
qa-local/
  README.md          ports, accounts, commands, real vs fake, last verdict
  docker-compose.yml
  setup.sh           first run: build, start, wait until healthy, seed
  reset.sh           wipe data and restart (see section 6)
  status.sh          or call this skill's scripts/status.sh
  e2e.(py|mjs)       scripted pass, writes into runs/
  runs/              dated outputs
```

Start from `references/qa-local-readme-template.md`. Conventions:

- **Accounts:** one per role, plus one with no role and one pending validation. One shared password, written in the README and marked "local only". A real person's address comes from an environment variable, never from a file.
- **Ports:** pick unusual ones. 8080 and 8081 are often taken by another project. Check with `status.sh` and write the choice in the README.
- **Database:** a dedicated name such as `app_qa`, so the development database is never touched.
- **Env files:** committed files hold placeholders only. Real values come from the user's environment or a secret store.

## 5. Parity with the deployment

- Build the image with the deployment Dockerfile or the CI job that builds it. A hot-reload dev server is not what ships.
- Run the real migrations on an empty database. If possible, also on a database at the previous release, since the new schema meets the old code during a rollout.
- Keep production's variable names. Only values differ.
- Build from the commit to be released and record it. Prepared images are not necessarily running images: after a rebuild the container must be recreated. `status.sh` flags a container running an older image than its tag.
- Anything that still differs from production goes in the README.

## 6. Operate safely

- **Status first.** `scripts/status.sh -f qa-local/docker-compose.yml -p 5174,18081 -u http://localhost:18081/health`. It changes nothing.
- **Reset only on request.** A reset deletes volumes. Before running one, say which instance (project name, ports) and which script, and ask whether someone is mid-test. "Restart" and "reset" are different commands; do the lighter one unless told otherwise.
- **Build before deleting.** In `reset.sh`, a failed build must stop the script before any data is removed.
- **Name the script.** When a copy of the same script exists elsewhere (in the repo and in a workspace folder), say which one ran. They drift apart.
- **Version what recreates the stack.** A compose override or token issuer kept as a loose file outside git cannot be rebuilt on another machine.
- **Stop only what you started.** `docker compose -p NAME down` for your own project. No `docker system prune`.

## 7. Run, record, conclude

1. Run the scripted end-to-end pass and keep its output in `runs/<date>`.
2. Label each result with the strongest evidence you actually have: rule validated by its owner, implemented, automated test, observed in a browser, integration run, deployed. A fake that accepted something does not validate a rule.
3. End with two columns:
   - **Proven locally:** what the run showed, with the commit it ran on.
   - **Not provable locally, check on staging:** the real login provider, real mail delivery, corporate network filters and certificates, production data volume, cold start times, cloud permissions and secrets.

The deployment decision belongs to the user. Report the verdict and stop there.

## 8. Pitfalls

- A corporate TLS proxy breaks image builds and downloads. Fix the CA bundle. Never disable verification.
- Private package feeds need a login at build time (cloud CLI login, registry token). Pass it as a build secret. Never write a token into a compose file or a document.
- `.env` files with Windows line endings break `source`. Load them with a dotenv library.
- Do not sleep a fixed time after starting. Wait on health checks, because the first build is slow.
- A port can be held by a native process (a dev server, a jar) rather than Docker. `status.sh` names the owner.
- Docker must be running before anything else. `status.sh` says so first.
- Stopping only the database of a stack leaves the services with a `restart: on-failure` policy restarting forever (hundreds of restarts in a few days is common on a laptop). In a QA compose file use `restart: "no"`, and stop a stack as a whole (`docker compose -p NAME stop`), never piece by piece. `status.sh` flags any container with 3 or more restarts.
- Several compose projects can coexist on one machine under different names (a campaign, a check, a recipe). A stack started with `-p NAME` is invisible to a plain `docker compose ps` run in its folder: pass the name to `status.sh -n`.

## Scripts

- `scripts/status.sh [-f COMPOSE_FILE] [-n PROJECT] [-p PORTS] [-u URL]...`: read-only. Shows containers with state, health, restart count and image age, flags a container running an older image than its tag or restarting in a loop, lists who holds each port, probes URLs (TLS never disabled). Exit 1 when a problem is found.
