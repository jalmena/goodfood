# Architecture

goodfood is one container with one data directory. Nothing else is required: no database server, no queue, no outside service. This document says how it is put together and why; [PRODUCT.md](PRODUCT.md) says what it is for and [DESIGN.md](DESIGN.md) how it looks.

Most of what follows is the plan. The last section says what is built today.

## Shape

- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2 with Alembic, on SQLite in write-ahead mode.
- **Frontend**: React 19 and TypeScript, built with Vite, installed on the phone as a PWA and served by the backend.
- **One image** holds both. It listens on one port, answers `/healthz`, and is meant to sit behind the home's reverse proxy and VPN.
- Settings are environment variables prefixed `GOODFOOD_`.

The stack is the one the author already maintains in another self-hosted app, so there is one toolchain to keep up. Python is also where the libraries for OCR, speech and optimisation live.

## The data directory

Everything goodfood owns is under `/data`: the database, `inbox/` (scans waiting to be read), `blobs/` (receipt images, named by their hash), `backups/` and `backup.key`, the key of the backups when the operator set no passphrase. Backing up that directory backs up everything.

## Knowing what is at home

The inventory is a belief, not a ledger.

- An append-only **event log** records what happened: bought, cooked, answered in a review, corrected.
- **Beliefs** are derived from it: for each food, where it is, roughly how much, how sure goodfood is, and until when it should be good. Confidence falls with time and rises with evidence.
- Because beliefs are derived, goodfood can always say why it thinks something is at home, and a wrong event can be undone without repair work.
- The catalogue of foods ships as a file and is never edited by use. What is a household's own, such as keeping onions in the fridge, is a small table laid over it when a request comes in. A food the catalogue splits into finer ones is retired, not removed, so what a kitchen holds of it stays.

Receipts arrive as files in `inbox/`, which the home shares on its network so the scanner can write there. Each one is read with RapidOCR (ONNX Runtime), parsed with rules written for the chain and checked against its total, then matched to foods with a table of aliases that learns from every correction. The result is a draft purchase the owner confirms on one screen.

## The menu

The menu is the home screen, which the interface calls *la carta*. Recipes are scored against the beliefs: how much of the dish is at home, what will spoil first, the season, novelty, and what the week asks for. Diets and allergies are filters applied before any scoring, by rule. The menu is the best-scoring set that is also varied, and it is recomputed whenever something changes. Dishes are picked one at a time: what would use up food about to spoil, then what can be cooked whole with what is at home, then what lacks something; among those, a couple of each cuisine before any more, and a dish built on a different main ingredient before one that repeats it. It is scoring with this greedy pick, and so is the plan of a shopping trip; the constraint solver the plan kept in reserve has not been needed.

## Diners

Whoever eats at the home has a profile: a way of eating, allergies, dislikes and an appetite measured against the portion a recipe is written for. The owner's also holds a goal, which is the only one read. Those who sit down to a meal are a table, and everything is worked out for a table: the version of a dish all of them can eat, the foods none of it may hold, and the portions it comes to. The menu is composed for the owner and the guests switched on that day; the days the home holds and the shopping list are the owner's alone, at the size of their meals. A food somebody avoids never stands in for another. A guest added on the spot is a profile like any other that holds for one day of the household's calendar: the day after it is no longer listed, and nobody has to take it away.

## Stand-ins

A table that ships with goodfood says which food can take the place of which: how much of it replaces the other, by weight, and what the cook does differently. It is written and checked ahead of time, like the recipes. A stand-in that leaves the dish what it is, one pasta shape for another, is taken for any ingredient; one that changes it a little, fried tomato for crushed, is taken for what goes with a dish and for its seasoning, and for a main ingredient only where the recipe accepts it by name. A recipe can also mark an ingredient as exact.

One function answers how far the home covers an ingredient, with the food itself and with its stand-ins, and everything asks it: the menu when it weighs a dish and counts the days the home holds, the dish when it marks what is at home and takes food from the pantry on being cooked, and the shopping list when it works out what is short. What a dish uses as an ingredient in its own right is not also counted as standing in for another.

## The shopping list

The list is worked out like the menu, each time it is asked for. goodfood counts the days of menu the home holds, picks the dishes worth a trip (fresh ones first while fresh days are short, varied as the menu is), and lists what they lack: under the greengrocer what is sold loose, by the piece or by weight, and under the supermarket everything else, rounded up to packs. It adds what the household has had and is short of, and a jar of pulses when too little is at home for a vegetarian guest nobody expected.

Only the owner's word is stored: the lines they wrote, which may be anything at all, and the proposals they turned down. A tick is a purchase in the event log, so what is ticked is at home at once and a slip is undone like any other event.

Every change to the list is put or deleted, never posted blind, so it can be repeated without harm. The page keeps the last list it was given and whatever it could not send, and sends it when it finds the server again: a shop is where the list is needed and where the connection is worst.

## The week

The week is worked out like everything else, each time it is asked for. It looks at the last seven days of meals goodfood knows of: the dishes marked as cooked, each counted for what the owner ate of it at their own size of meal, and the meals eaten away from the pantry that the owner wrote down. A meal eaten out is an everyday plate from a list that ships with goodfood (a paella, a sandwich, lentils with chorizo), one of goodfood's own dishes, or just a name. A name alone is listed and counts for nothing. Those written meals are the only thing stored.

From the meals it reads six things, each against a yardstick it names and says how firm it is: protein at each meal, which is an estimate; vegetables and fruit, legumes, fish and meat, which are official recommendations; and how many different plants, which is still argued about. It gives no figure for a dish and no daily total, because it does not see everything anybody eats. The owner's goal decides which reading comes first.

The same reading says what the week asks of the next dishes, and that is how the compass works for its owner without being looked at. Once it has seen three meals it names what it has seen too little of, legumes or fish, reading each weekly yardstick at the pace of the meals it saw, so that a home which writes down its dinners alone is not told it eats no fish because of lunches nobody mentioned. It says when it has seen the meat the guidelines stop at. And it carries what the owner's goal asks of every meal: enough protein to gain muscle or lose fat, vegetables otherwise. The menu and the plan of a shopping trip weigh every dish for that, by what one meal of the owner's holds of it: a nudge among dishes that are otherwise alike. It never hides a dish and never sends anybody shopping. One dish on the menu says it for each thing the week is short of.

Protein comes from the ANSES-CIQUAL table, whose figures sit beside each food in the catalogue with the code of the row they were read from; the columns used are kept in `backend/sources/ciqual/` and a test reads every figure again from them. A plate is described by the table's own row for that dish, or by the foods it is made of.

## After cooking

A cooking is one group of events: the dish, and what it took from the pantry. What the owner says of it afterwards is one row beside that group: how much they liked the dish, what to remember the next time, and whether they would rather not say. It is not an event, because it is not about the food at home; it hangs from the group, so a cooking that is taken back takes it along without anything being deleted.

It is read where it changes something. The menu lifts a dish that was worth repeating and says so, and leaves out one that did not convince until eight weeks have gone, as does the plan of a shopping trip; the days the home holds do not count on it either. The dish says back, in a sentence, what was said the last time. A food said to have run out is an ordinary event of the pantry, taken back like any other. When the last thing cooked has no answer, the menu carries one question about it, from half an hour after the cooking to a day and a half, and never about an older one. The week lists each dish with what was said of it, and is where an answer is changed later.

Who eats today is not the server's to remember. The page says it with every menu it asks for and keeps it on the phone for the day; the server only marks the guests who are here for today alone, so that they start at the table.

## Notices

A notice is one POST to an address the operator gives, with a title, a sentence and where in goodfood it leads. goodfood holds no key to the system that takes it: a webhook of Home Assistant is enough, and anything else that takes a POST will do. Without an address nothing is sent.

Once a day, past an hour, the server works out the home as its owner would find it on opening goodfood and looks for something worth saying, in this order: the backups are not being made; a trip is worth making and the list is ready; something will not keep past tomorrow and a dish on the menu uses it. The first that holds is the day's notice, and a kind that reached the owner in the last three days is skipped. The decision is kept, one row for each day, so it is made once; a notice that could not be delivered is tried again at the next look of the same day, and a day with nothing to say is a day without a notice. The same quarter-hourly look that writes the backups does this after them.

## Models

None is required. Reading receipts, transcribing dictated purchases (Parakeet, ONNX) and matching text to foods run on the server's processor. A connector for an OpenAI-compatible model is part of the plan, and it stays off unless the operator switches it on. Recipes come from a library written and checked ahead of time, never from a model at the moment of asking.

## Accounts and safety

- One local account, claimed on the first visit; no open registration. The password is kept as an argon2 hash and a session as the SHA-256 of a token that lives only in the browser's cookie.
- A request that changes anything is accepted only from goodfood's own pages, which the browser itself vouches for.
- Requests are accepted only for private addresses and for hostnames the operator lists, which blocks DNS rebinding.
- An encrypted backup is written every night inside the data directory: a tar archive in the age format, holding a manifest and a copy of the database taken with SQLite's online backup. It is read back before it is given its name, decrypted, checked by SQLite and counted table by table against the copy it was made from, so a file that looks like a backup has restored once already. The newest of each of thirty days and of twelve months is kept.
- The server looks every quarter of an hour whether the night's backup is due: it is, once the hour has passed in the household's zone and the day has none, so a server that was off at three writes it when it comes back. A night that fails is tried again at the next look and shows in `/healthz` and in the settings; it never stops the server.
- The key is the operator's passphrase, or one goodfood makes and keeps beside the database. Encryption is for the copy that leaves the machine: whoever holds the data directory holds the database anyway.

## What is built

| Slice | Contents | State |
| --- | --- | --- |
| 0 | The skeleton: backend, frontend, container, and the menu screen in its final design from seed data | Done |
| 1 | Foods, recipes, beliefs and a real menu | Done: the pantry and its walk through the kitchen, twenty-two recipes, the dish page, and the menu worked out from them |
| 1b | Diners with profiles, and food that stands in for other food | Done: a table decides the version, the limits and the portions of every dish; a written table of stand-ins, with the recipe's last word |
| 2 | The shopping list, and ticking it | Done: the list made for the coming days, split by shop and in sold sizes, ticked on a phone with or without a connection |
| 3 | Receipts from the inbox | Planned |
| 4 | The weekly compass and stages | Done: the week read against its yardsticks and shown, meals eaten out written down by name, and what the week and the owner's goal ask weighing on the menu and on the shopping list |
| 5 | Dictating the greengrocer haul | Planned |
| 6 | Notifications and backups | Done: a backup written every night, read back before it is kept and restored by hand; one notice a day, sent to an address the operator gives |

The household says four things about itself in the settings: where it keeps each food, how many portions it cooks at a time, which is what a dish opens at and what the menu weighs it for, how many days of menu it shops for, which is what the shopping list plans towards, and what its kitchen has, which decides the dishes it is offered. `GOODFOOD_KITCHEN` is where an operator says that last one before anybody has.

Described here or in [PRODUCT.md](PRODUCT.md) and not built yet, besides the slices marked as planned:

- the connector for a language model;
- the one-minute review before shopping;
- a menu that learns from what is picked, repeated and passed over: today it prefers a dish never cooked, rests one just cooked and follows what the owner says of a dish after cooking it, and no more;
- longer dishes for a weekend and the bases they leave: a recipe can be marked for a weekend, and none is yet;
- importing a recipe from a site;
- spending and the rhythm of past purchases, which wait for receipts.
