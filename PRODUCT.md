# goodfood: product definition

goodfood is a self-hosted personal food assistant. It knows roughly what is at home, how its owner wants to eat and what they are training for, and it answers one question well: what is worth cooking now. It is not a recipe box, a calorie counter or an inventory manager.

This document records what the product owner decided in the discovery conversation of 28 and 29 December 2026, and approved as written. The visual identity is in [DESIGN.md](DESIGN.md).

## Principles

- goodfood works for its owner, never the other way round. Opening it shows good ideas to eat, not chores.
- Usability beats completeness. An approximate picture that needs no effort beats an exact one that gets abandoned.
- Food should be healthy and also a pleasure. A dish that is nutritionally right and dull is a failure.
- Nutrition is grounded in evidence and never dogmatic. Facts, estimates and general advice are told apart, with no false precision and no medical claims.
- Nothing piles up. What the owner ignores expires quietly; there is never a count of things to update.
- Everything stays at home. No paid API and no service that receives personal data.

## The first household

The product is built first for one home, and its shape follows from it:

- One cook, who eats alone on some days and with company on others, so portions are chosen when a dish is picked.
- An omnivore, currently eating to gain muscle while training strength and climbing. Stages change, and the product must follow.
- A habitual guest who is ovo-lacto vegetarian and comes without notice. When they eat together, the dish is vegetarian for both.
- About 15 minutes of hands-on work on a weekday; time the oven works alone does not count. Some weekends there is time to cook slowly, some there is not.
- A basic kitchen: a hob, a blender and one oven, which is a combination microwave with forced air and a crisp plate. No conventional oven, pressure cooker, air fryer or food processor.
- Shopping at one supermarket chain and at the corner greengrocer, who gives no itemised receipt.
- Meals covered: midday at home, dinner, breakfast and snacks.

## The carta

The home screen is *la carta de casa*: an open menu of dishes for the coming days, built from what is at home. The owner picks what they fancy each day and the rest readjusts. No dish is assigned to a day.

- Dishes that use what will spoil first come at the top, under "Conviene gastar pronto"; the rest under "Cuando te apetezca".
- Every dish says the minutes of hands-on work, and gives one reason for being there: using something up, balance, the season, or simply appetite and novelty.
- Each dish carries an egg whose yolk shows how much of it is already at home.
- The carta always holds dishes that work as vegetarian with what is at home, because the guest cannot be predicted.
- Half the dishes are new and half are known to begin with; the proportion adapts to what is picked, repeated or passed over.
- Seasonal fruit and vegetables are preferred. It is a nudge, not a rule.
- On a weekend with time, goodfood may offer a longer dish that also leaves bases for the week. It is an offer, never a plan. Prepared bases are kept as food at home, with their own date.
- An autonomy figure, "5 días de carta", says how many days of good eating the home holds, fresh food and pantry counted apart.

## Knowing what is at home

The inventory is a belief with a level of confidence, not a ledger. The gestures below are the ones the owner said they would really do.

What comes in:
- A walk through the kitchen: goodfood shows the usual foods zone by zone (fridge, freezer, cupboards) and the owner taps what is there. The first walk starts from nothing; any later one starts from what goodfood already believes, so only what has changed needs a tap.
- Ticking the shopping list while shopping. What is ticked is at home.
- A scan of the paper receipt, read on the server, which corrects quantities and brings prices. It comes from the home scanner, which has a button of its own for goodfood, or as a photo from the phone.
- Dictating the greengrocer haul ("tomates, calabacines y un kilo de naranjas"), transcribed on the server.

What goes out:
- One tap when a dish from the carta is cooked.
- The rhythm of past purchases, which says how fast staples are used.
- Time: perishable food that nobody confirmed is assumed gone when its window closes.

Where things are kept:
- The catalogue proposes a usual place for each food. Where a household really keeps it is the household's to say, food by food, in the settings: goodfood then asks about it in that zone and gives it the shelf life it has there.

Keeping it honest:
- A one-minute review before shopping, showing only what is doubtful and what would change a decision.
- A question is asked only when its answer changes what goodfood proposes.
- None of the gestures is compulsory. Skipping them lowers confidence; it breaks nothing.
- A list is never changed silently.

## Recipes

- goodfood ships with its own library of original recipes, each with its vegetarian version, its real hands-on time and the equipment it needs. Recipes are not generated on the fly.
- The library started with twelve recipes, ten dishes and two breakfasts, and grows in batches that take in what the owner says about each dish. The second batch is ten dishes for a store cupboard: tins, pasta, rice, pulses and eggs.
- A recipe is checked by rule against the kitchen it is written for: its times, its temperatures and its equipment. It says plainly that it has not been cooked in this kitchen until the owner cooks it and says how it went.
- A food at home can stand in for the one a recipe asks for: garlic powder for garlic, fried or fresh tomato for crushed. Which food stands in for which is written down ahead of time, with what the cook does differently, and each recipe has the last word on what it takes. The carta counts such a dish as at home and says it is cooked with a change; the dish says what to use and how; the shopping list does not send for what something at home covers.
- A dish opens for one portion, a number the owner sets in the settings. With the guest at the table it opens for one more.
- The owner can import recipes from sites they like, for their own use.
- Four families of cuisine carry weight: Spanish and Mediterranean, East and South-East Asian, Indian and Middle Eastern, Latin American.
- Recipes are written for the kitchen that exists. Here the only oven is the combination microwave, so its cavity, its top temperature and its crisp plate set what a recipe may ask for. The owner says what the kitchen has in the settings, and a dish that needs anything else is not offered.
- The owner gets by in the kitchen and wants to learn: every recipe is to teach one thing about cooking. Each of the twenty dishes introduces a technique and explains it; the two breakfasts do not yet.
- Marking a dish as cooked is one tap, and the tap is answered. The screen marks the moment, the one time the application moves, and then asks what only the cook knows, none of it owed: how the dish turned out, what to remember the next time, and whether anything ran out. A dish worth repeating comes back sooner and says so; one that did not convince stays off the carta and out of a shopping trip for eight weeks; the dish says back what was said of it the next time it is opened; what ran out leaves the pantry. When the cook says nothing about how it was, the carta asks once more after the meal, and then forgets. What was said of a dish shows beside it in the week, where it can be said again at any time. Taking a cooking back asks first.

## Nutrition

- A weekly compass, not daily accounting: a few indicators over the last seven days, shown as ranges. No figures per dish unless asked.
- It watches what the owner chose: protein at each meal; vegetables, fruit and variety; red and processed meat; legumes and fish.
- It works from ranges per meal and asks for no body data.
- The compass works without being looked at. A dish that brings what the week has seen too little of is offered first and says so; meat waits once the week has had its share; and what the owner is after, protein for muscle or for losing fat, vegetables otherwise, is asked of every dish. The shopping list is planned the same way. It is a nudge among dishes that are otherwise alike: it never hides one, and it never speaks before it has seen a few meals.
- A meal eaten out, or cooked by somebody else, is written down by searching for it by name and picking it. It is taken as a standard plate, counts for the compass alone and never touches the pantry.
- Goals belong to a stage (general health, maintenance, fat loss, muscle gain) that the owner changes when life changes.
- In the current stage the leading indicator is protein spread across the day, which is why breakfast and snacks are covered.
- Every statement is labelled as established, estimated or disputed. Figures gathered during discovery, to be checked against their sources when implemented: protein for people who train, 1.4 to 2.0 g per kg a day (ISSN position stand), with about 1.6 enough for most (Morton et al. 2018, the exact plateau disputed); the surplus needed to gain muscle is not well established; energy equations are off by 10% or more for an individual.
- Reference values come from EFSA. Food composition comes from the ANSES-CIQUAL table and USDA FoodData Central, packaged products from Open Food Facts, shelf lives from USDA FoodKeeper and the FDA's storage chart, seasons from the Spanish Ministry of Agriculture's calendars of seasonal fruit and vegetables. All are open and kept locally. The Spanish BEDCA table is not bundled: its terms require authorisation.

## Shopping

- goodfood decides when a trip is worth it; there is no fixed calendar. It says so when autonomy runs low and brings the list already made.
- The supermarket and the greengrocer run on different clocks, because their food spoils at different speeds.
- Lists take into account what is at home, what the carta will need and the sizes food is sold in.
- A trip is made for a week of carta, a number of days the owner sets in the settings. About half of those days count on fresh food; more would spoil before it is cooked.
- Spending is shown discreetly in the background. Price does not influence the carta.

## Diners

- The owner and their guests each have a profile, editable in the app: name, way of eating, allergies and intolerances, dislikes. Habitual guests are kept; an occasional one can be added on the spot.
- A profile also says how much somebody eats, against the portion a recipe is written for. The owner's says, besides, what they want from their food: to eat well, to stay as they are, to lose fat or to gain muscle. A guest is not asked: the week that a goal steers is the owner's. A portion is then a meal at the size of whoever eats it: a dish opens with one for each diner at the table, and the carta, the days it counts and the shopping list are worked out for what they really eat.
- A dish comes in the version everybody at the table can eat, without anything any of them is allergic to or would rather not find on the plate. A dish that cannot be cooked that way is not offered.
- Diners appear by name ("Hoy come Ana"), never by a pronoun.
- Allergies are hard limits, enforced by rules and never left to a language model.
- A safety pantry of long-life vegetarian protein, so an unplanned guest is always covered.

## Notifications

Few and useful: at most one a day, and only when it helps ("take the salmon out of the freezer for tomorrow", "a trip on Thursday would be worth it").

- They reach the phone through the home's own Home Assistant, which the owner chose over a notification of the browser and over a service of its own: goodfood hands each notice to it and talks to nothing outside the home. The last stretch, from Home Assistant to the phone, is its app's: the push service of the phone's maker, unless the app is set to keep a connection of its own.
- Three things are worth one today: the home is running out of menu and the list is made; something will not keep past tomorrow and a dish on the menu uses it; the backups are not being made. What was said is not said again for three days.
- Taking something out of the freezer for tomorrow is not said yet: no dish belongs to a day, so goodfood does not know what tomorrow's is.

## Where it runs

- On the owner's home server, as one container with one data directory, reached from the phone over the home network or its VPN. Android first, installed as an app.
- Everything runs at home. Reading receipts, transcribing speech and matching receipt lines to foods work on the server's modest processor. Recognising food in photos and writing recipes do not, so the product does not depend on them.
- A standard connector for a stronger language model is built and left switched off.
- Receipts reach goodfood through a folder it watches, shared on the home network so the scanner can write to it.
- The project is public on GitHub from the start. No personal data lives in the code.
- goodfood keeps its own encrypted backups inside its data directory: one every night, with nothing to set up, read back before it is kept. The settings say when the last one was made. Copying them to another machine, and keeping their key apart, is the owner's to do.

## Decided against

- Reading purchases through the supermarket's loyalty app: its private interface breaks often and profiles the shopper.
- Photographing groceries or the fridge: local models recognise too little.
- Taking receipts from the home's document archive (Paperless-ngx): goodfood reads them with its own OCR, so the scanner sends them straight to it.
- Recipes generated by a model at the moment of asking.
- A light theme.
- Lunchboxes to take away.

## Later

Ideas the owner wants kept in view and not built yet.

- A cook's level. What the owner learns from each recipe adds up, and makes them rise as a cook. A secondary feature, by the owner's word on 31 December 2026: not to be developed for now. What it would count is already kept, since every dish cooked is recorded with its recipe, so the level can start from the first dish ever cooked.

## Open

- Whether training is declared by hand or read from a device.
- How the one-minute review and the dictation look and feel.
- What works without connection at the shop.
