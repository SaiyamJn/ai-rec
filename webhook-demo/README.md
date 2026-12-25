# Customer website for AiREC

A small Next.js and three.js website that plays the part of one of AiREC's customers. It connects with the API key it got on AiREC, asks the engine for recommendations and receives the webhooks AiREC sends back. It shares no code with the rest of the repository; it only talks to the webhooks service over HTTP.

## Run it

Needs Node 20 or later, and a running AiREC with at least one trained project.

```bash
cd webhook-demo
npm install
npm run dev
```

Open http://localhost:4000. If AiREC runs elsewhere than on `localhost` with its default ports, copy `.env.example` to `.env.local` and change the addresses there.

## The steps

Everything in the 3D view can be clicked, and everything in it can also be done in the panel.

1. **Your app.** Register the website on AiREC's **Webhooks** page with the webhook address shown here, then paste the API key you get. **Send test** on AiREC's page checks the webhook address.
2. **Kind.** Choose what to recommend. Each kind needs a trained model in AiREC:

   | Kind | Model type | Trained from |
   |---|---|---|
   | More like this | Content | Items file |
   | Picks for a person | Collaborative | Ratings file |
   | Similar and well rated | Hybrid | Both files |
   | Match my needs | Parameter-driven | One file with a column to recommend |

3. **Ask.** Pick an item or a person on the turntable, or click the tubes to set the values you need.
4. **Results.** The ring around a product shows how well it matches. Open, view, skip or rate a product to send feedback. "Use this in your own code" shows the request that was made.
5. **Webhooks.** Every webhook arrives as a parcel. Click one to see its payload and whether it matches the API response. "Fail" and "Too slow" make this website answer AiREC with an error, or after its 10 second limit.

Training a model in AiREC also sends a "Model ready" webhook to every registered app. A new model then appears under **Kind** without a reload.

## How a customer's website uses AiREC

- The API key stays on the website's server (`src/lib/server.js`). The browser calls the website's own `/api/airec/…`, which adds the key.
- `src/app/api/webhook/route.js` receives the webhooks. AiREC signs each one: `X-AiREC-Signature` is `sha256=` and the HMAC-SHA256 of the request body, made with the API key. Anything without a valid signature is refused.

## When no webhook arrives

**Your app** says so when AiREC sends this app's webhooks to another address. **Send test** on AiREC's Webhooks page shows what went wrong. AiREC in Docker reaches this website too: there, `localhost` in a webhook address stands for the computer Docker runs on.

## Good to know

This is a tool for your own machine: nothing asks for a login. The key is kept in `.airec-key` (not in Git), or comes from `AIREC_API_KEY`. Received webhooks stay in memory until the website restarts.
