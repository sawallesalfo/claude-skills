# Local QA, <project name>

Everything runs on this machine: <what is real>. <What is faked> replaces <the external it stands for>. Nothing leaves the machine except <the one real outbound call, or "nothing">.

Last verdict: <date>, commit <sha>, see [Verdict](#verdict).

## What is real and what is fake

| Part | Real or fake | Stands for / notes |
|---|---|---|
| <app service> | real | built from <Dockerfile path>, same as deployment |
| <database> | real | <engine and version>, database `<name>_qa` |
| <auth fake> | fake | replaces <provider>; signs with <algorithm>, same `iss`, `aud`, claims |
| <mail fake> | fake | Mailpit, inbox on http://localhost:8025 |
| <external API> | fake / real | <fixtures, or the one real outbound call> |

## Ports

| Part | Port | Remark |
|---|---|---|
| Frontend | <port> | |
| Server | <port> | 8080 and 8081 are often taken by other projects |
| Database | <port> | |

## Sign in

URL: http://localhost:<port>. Password, the same for everyone: `<password>`. It exists only in this local setup, it is not a real account.

| Email | Name | Role | Used for |
|---|---|---|---|
| `<role>@<project>.test` | | | |
| `norole@<project>.test` | | none | must be refused everywhere |
| `pending@<project>.test` | | pending | the validation scenario |

A real person's address for a demo comes from the `QA_ACCOUNT` environment variable, never from this file.

## Commands

Prerequisites: <Docker running, runtime versions, login to a package feed if the build needs one>.

| Command | Effect |
|---|---|
| `./setup.sh` | First run: build, start, wait until healthy, seed |
| `./status.sh` | Read-only status: containers, ports, URLs |
| `./reset.sh` | **Deletes the data** and restarts. Ask first: another person may be in the middle of a manual test |
| `<e2e command>` | Scripted end-to-end pass, output in `runs/` |
| `docker compose logs -f <service>` | Logs of one service |

## Verdict

Fill in after each run.

Run: <date>, commit `<sha>`, script `<which setup/reset script ran>`.

| Result | Evidence level |
|---|---|
| <scenario> passed | rule validated / implemented / automated test / observed in browser / integration run / deployed |

**Proven locally:** <list>

**Not provable locally, check on staging:** real login provider, real mail delivery, network filters and certificates, production data volume, cold start, cloud permissions and secrets, <project-specific items>

Deployment decision: the owner's.
