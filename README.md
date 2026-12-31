# goodfood

A personal food assistant for your own server. It knows roughly what is at home, how you want to eat and what you are training for, and it answers one question well: what is worth cooking now.

It is early. Today it ships twenty-two recipes, keeps a rough picture of the pantry that its owner corrects by tapping, and works the menu out from both, *la carta* as its screen calls it: what is worth cooking now, what would use up food about to spoil, what each dish still lacks, and what at home can stand in for it. It makes the shopping list for the coming days, split by shop, and lets it be ticked on a phone with or without a connection. It has one account, claimed by whoever visits first, so claim it as soon as it is up. It reads the last seven days of eating as a weekly compass, each reading against a yardstick it names, takes a meal eaten out written down by name, and lets what the week is short of weigh on the menu and on the list. When a dish is cooked it asks how it turned out, and the menu follows the answer. It keeps its own encrypted backups, written every night and read back before they are kept, and it can send one notice a day through a webhook of your own. Receipts are not built yet. [ARCHITECTURE.md](ARCHITECTURE.md) has the table of what is built and what is planned.

- [PRODUCT.md](PRODUCT.md): what it is for and the decisions behind it.
- [DESIGN.md](DESIGN.md): the identity, locked. The logotype, the typefaces and the tools that build them are in [brand/](brand/).
- [ARCHITECTURE.md](ARCHITECTURE.md): how it is put together.

## What is where

| Path | What it holds |
| --- | --- |
| `backend/` | The server: the Python package in `src/goodfood`, its migrations in `alembic/`, its tests, and in `sources/` the published figures the catalogue was checked against. |
| `frontend/` | The interface, in React and TypeScript. `src/app` is the shell and its routes, `src/features` has a folder for each screen, `src/design-system` the tokens, the stylesheet and the components every screen shares, and `src/lib` the client of the API and the texts. |
| `brand/` | The identity: the logotype, the typefaces and the tools that build them. |
| `deploy/` | The image and the compose file. |

Code, file names and addresses are in English. The interface speaks Spanish, and its words are in `frontend/src/lib/strings.ts` and `backend/src/goodfood/words.py`, with the names of foods, plates and recipes in `backend/src/goodfood/library/`.

## Running it

One container, one data directory, nothing else:

```sh
docker compose -f deploy/compose.yaml up -d
```

Then open `http://<host>:8470`. The interface is in Spanish.

## Backups

goodfood writes an encrypted backup of everything it owns every night, after three in the morning in the household's time zone, into `backups/` inside the data directory. It reads each one back before keeping it, and keeps the newest of each of the last thirty days and of each of the last twelve months. Nothing has to be set up for that.

Two things are yours to do. A backup on the same disk does not survive the disk, so copy `data/backups/` to another machine with your usual tool. And a copy cannot be read without its key, so keep the key somewhere else too: it is the passphrase in `GOODFOOD_BACKUP_PASSPHRASE` when you set one, and otherwise a key goodfood makes the first night and keeps in `data/backup.key`.

The files are in the standard age format and open without goodfood (`age -d goodfood-backup-20270101T020500Z.tar.age | tar -t`). By hand, and to restore:

```sh
docker exec -u goodfood goodfood goodfood backup    # write one now
docker exec -u goodfood goodfood goodfood verify    # would the newest one restore?
# Into a fresh, empty data directory, with the container stopped and the key in a file of its own:
docker run --rm -v ./data:/data -v ./backup.key:/backup.key:ro ghcr.io/jalmena/goodfood:<version> \
    goodfood restore /data/backups/goodfood-backup-20270101T020500Z.tar.age --passphrase-file /backup.key
```

`goodfood restore` refuses a data directory that already holds a goodfood unless it is given `--force`. The owner reads how the backups are in the settings, and `/healthz` says it to whatever watches the server: `ok`, `late` when a night went by without one, `none` before the first, `off` when `GOODFOOD_BACKUPS` is false.

## Notices

goodfood can say one thing a day to its owner's phone, and only when it helps: the home is running out of menu and the list is made, something will not keep past tomorrow and a dish uses it, or the backups are not being made. It looks once a day, after ten in the morning, and what it said is not said again for three days.

Each notice is one POST to an address you give, so goodfood needs no key to anybody's system. Home Assistant takes it with a webhook automation and passes it on to its app on the phone:

```yaml
alias: goodfood
triggers:
  - trigger: webhook
    webhook_id: goodfood-something-long-of-your-own
    allowed_methods:
      - POST
    local_only: true
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "{{ trigger.json.title }}"
      message: "{{ trigger.json.message }}"
      data:
        clickAction: "{{ trigger.json.url }}" # where a tap leads, on Android
        url: "{{ trigger.json.url }}" # and on iOS
        tag: goodfood # a new notice takes the place of the one before
```

The id of the webhook is all that guards it, so make it long and keep it to yourself. `local_only` holds it to the home network, which is where goodfood calls from.

goodfood itself talks to nothing but that address. From Home Assistant to the phone a notice travels as any other of its app's does: through the push service of the phone's maker, which can read it, unless the app keeps a connection of its own to Home Assistant (*Persistent connection* on Android, the internal network on iOS).

Then tell goodfood where that is, in the compose file:

```yaml
      GOODFOOD_NOTIFY_URL: "http://homeassistant.local:8123/api/webhook/goodfood-something-long-of-your-own"
      GOODFOOD_PUBLIC_URL: "https://goodfood.example.home"   # where a tap on a notice should lead
      # GOODFOOD_NOTIFY_HOUR: "10"
```

The settings have a button that sends one to try it. Home Assistant answers a webhook the same way whether it knows it or not, so a try that reaches no phone means the automation is the place to look. What goes out is JSON with `title`, `message`, `kind` (`trip`, `soon`, `backup` or `test`), `path` and `url`, which is `GOODFOOD_PUBLIC_URL` followed by the path and is empty without it: anything else that takes a POST can stand in for Home Assistant.

## Working on it

```sh
cd backend && uv sync && uv run goodfood serve          # the API on http://127.0.0.1:8080
cd frontend && corepack pnpm install && corepack pnpm dev   # the interface on http://127.0.0.1:5173
```

Checks: `uv run pytest`, `uv run ruff check .` and `uv run mypy` in `backend/`; `corepack pnpm build` in `frontend/`.

End to end: `corepack pnpm build && corepack pnpm e2e` in `frontend/` walks the built interface in a phone-sized browser against the real server, on a data directory of its own and with a receiver of its own for the notices, and checks every screen it visits for accessibility. The first time, `corepack pnpm exec playwright install chromium` fetches the browser.

Every push to `develop` and to `main`, and every pull request, runs all of it on GitHub (`.github/workflows/ci.yml`): the checks of each half, then the walk end to end and the image built and started, with an audit of the dependencies beside them.

To build the image: `podman build -f deploy/Dockerfile -t goodfood:devel .` (or `docker build`).

A release is `release/x.y.z` merged into `main`. The workflow in `.github/workflows/release.yml` then builds the image, publishes it as `ghcr.io/jalmena/goodfood:x.y.z`, tries it, tags the commit `vx.y.z` and writes the GitHub Release. The compose file in `deploy/` names that image.

## Licence

[AGPL-3.0-only](LICENSE). The typefaces in `brand/fonts/` are under the SIL Open Font License; their licences travel with them.
