# Cargo Desk: a logistics platform that runs on AiREC

A Next.js and three.js website that plays the part of a logistics and supply chain company. People plan shipments, book carriers, reserve storage and restock shelves on it. Meanwhile it recommends what fits, by itself: nobody has to ask, and there is nothing to configure but the API key. Every recommendation comes from AiREC.

<img src="../.github/assets/cargo-desk.webp" alt="The page for sending a shipment. Fresh food goes from Mumbai to London, and speed matters most. Beside it, AiREC recommends carriers with room for it that keep it cold, the fastest first, and like the one that was saved.">

It shares no code with the rest of the repository; it only talks to the webhooks service over HTTP.

## Run it

Needs Node 20 or later, and a running AiREC.

```bash
cd logistics-demo
npm install
npm run dev
```

Open http://localhost:4001 and paste the API key of an app from AiREC's **Webhooks** page. An app you already have will do. That is all.

If AiREC runs elsewhere than on `localhost` with its default ports, copy `.env.example` to `.env.local` and change the addresses there.

## What leads to which recommendation

| What people do | What AiREC is asked for |
|---|---|
| **Ship:** choose a route and a weight | Carriers that serve both cities and have the right kind of space, the ways to get there, and storage at the other end |
| **Ship:** choose the goods | Carriers and storage for them: cold for food and medicine, allowed to handle hazardous goods for chemicals. Electronics and medicine also need a carrier that can be tracked. |
| **Ship:** say what matters most | The same, with the lowest prices, the shortest times or the best on-time rates first |
| **Stock:** pick a product and an amount | Suppliers of that kind of product that take orders of that size, and what could replace the product or the materials it is made from |
| **Directory:** filter | What meets the filters |
| Open, save, book, or rate with 4 or 5 stars | More like it. The latest counts most, and a booking counts more than a look. |
| Press "Not for me", or rate with 1 or 2 stars | The same without it, from then on |
| **Overview:** nothing at all | The next step: a carrier for an order that waits at its supplier, storage where a shipment arrives, a supplier for the shelf that runs low |

The labels above each list say what it is based on. The **AiREC** page shows every request with its JSON, as it was sent. Clicks, bookings, ratings and skips also go to AiREC as feedback.

## Where the models come from

The catalogue in `data/` has 1,200 carriers, 1,694 lanes, 1,200 warehouses, 1,200 suppliers, 1,200 materials and 1,200 products. It is the invented sample data that comes with AiREC.

With a new key, the website first looks for models on AiREC that know this data, such as those behind **Logistics & supply**. It uploads the parts that no model knows yet, and AiREC trains on them. The platform can be used right away, and the recommendations appear as soon as each model is ready. In a test, all six were ready after 10 seconds. The new models are called "Cargo Desk carriers" and so on, and belong to the owner of the app.

## How it works

- `src/lib/ask.js` turns what people do into requests. To change what is recommended when, start here.
- `src/lib/desk.js` keeps what people did (in their own browser) and tells AiREC about it.
- `src/lib/airec.js` asks AiREC again whenever a request changes.
- `src/lib/server.js` is the only place that knows the API key. The browser calls the website's own `/api/airec/…`, which adds the key.
- `src/lib/models.js` finds the models, or has them trained.
- `src/scene/` has the globe and the shelves. Everything in 3D can also be done on the page.

## Good to know

- A day passes in six seconds, so that you can watch deliveries arrive. Nothing is really booked or paid.
- Three shipments are on their way from the start. **Forget what I did** on the AiREC page starts over.
- An app that was registered before apps had owners cannot train models until you save its webhook URL once on AiREC's Webhooks page. The key stays the same.
- This is a tool for your own machine: nothing asks for a login, and whoever opens it can replace the key. On a server, run `npm run build && npm start`, and put a password in front of it. The key is kept in `.airec-key` (not in Git), or comes from `AIREC_API_KEY`.
- AiREC answers 1,000 requests for recommendations per client in 15 minutes, and all visitors of this website count as one client. If many people use it at once, raise `RATE_LIMIT_TRAFFIC` in AiREC's webhooks service.
