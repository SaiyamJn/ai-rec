# Customer website for AiREC

A small Next.js and three.js website that plays the part of one of AiREC's customers. It connects with the API key it got on AiREC, uploads data of any kind, asks the engine for recommendations on it and receives the webhooks AiREC sends back. It shares no code with the rest of the repository; it only talks to the webhooks service over HTTP.

## Run it

Needs Node 20 or later, and a running AiREC.

```bash
cd webhook-demo
npm install
npm run dev
```

Open http://localhost:4000. If AiREC runs elsewhere than on `localhost` with its default ports, copy `.env.example` to `.env.local` and change the addresses there.

## The steps

Everything in the 3D view can be clicked, and everything in it can also be done in the panel.

1. **Your app.** Register the website on AiREC's **Webhooks** page with the webhook address shown here, then paste the API key you get. **Send test** on AiREC's page checks the webhook address.
2. **Data.** Upload your own CSV files, or use a model that is already trained.

   Uploading takes items (movies, cars, software, anything with one row per item), ratings (one row per person and item, with a rating or an amount such as hours), or both. The website guesses what the columns are for, and you can correct it. The files go to AiREC with the API key, AiREC trains on them, and the next step then offers the columns of your own data. Uploading both files trains two models: one that recommends by what items are like, and one that recommends to a person.

   Excel files need to be saved as CSV first. The limit is 50 MB.

   The kinds of recommendation, and what each is trained from:

   | Kind | Model type | Trained from |
   |---|---|---|
   | More like this | Content | Items file, uploaded in AiREC's Recommender Studio |
   | Picks for a person | Collaborative | Ratings file |
   | Similar and well rated | Hybrid | Both files |
   | Match my needs | Parameter-driven | Items file |

3. **Ask.** Pick an item or a person on the turntable, or click the tubes to set the values you need.
4. **Results.** The ring around a product shows how well it matches. Open, view, skip or rate a product to send feedback. "Use this in your own code" shows the request that was made.
5. **Webhooks.** Every webhook arrives as a parcel. Click one to see its payload and whether it matches the API response. "Fail" and "Too slow" make this website answer AiREC with an error, or after its 10 second limit.

Training a model also sends a "Model ready" webhook to its owner's apps. A new model then appears under **Data** without a reload.

## How a customer's website uses AiREC

- The API key stays on the website's server (`src/lib/server.js`). The browser calls the website's own `/api/airec/…`, which adds the key.
- `src/app/api/webhook/route.js` receives the webhooks. AiREC signs each one: `X-AiREC-Signature` is `sha256=` and the HMAC-SHA256 of the request body, made with the API key. Anything without a valid signature is refused.

## When no webhook arrives

**Your app** says so when AiREC sends this app's webhooks to another address. **Send test** on AiREC's Webhooks page shows what went wrong. AiREC in Docker reaches this website too: there, `localhost` in a webhook address stands for the computer Docker runs on.

## Good to know

An app that was registered before apps had owners cannot upload data until you save its webhook URL once on AiREC's Webhooks page. The key stays the same.

This is a tool for your own machine: nothing asks for a login. The key is kept in `.airec-key` (not in Git), or comes from `AIREC_API_KEY`. Received webhooks stay in memory until the website restarts.
