# Demo script

Recorded walkthrough: **[demo.mp4](./demo.mp4)** (~7 MB, H.264).

**Prep (off-camera):** `docker compose up --build`, open http://localhost:5173, UI language **EN**, logged in as `demo@example.com` / `demo12345`, Copilot open, conversation cleared.

| # | Time | Action | Copilot prompt / note |
|---|------|--------|------------------------|
| 1 | 0:00 | Show Auto Nexa logo, marketplace, PL↔EN toggle | Product intro |
| 2 | 0:30 | Sort listings (e.g. price), open one card | Classic browse |
| 3 | 1:00 | Buy via Copilot | `Looking to buy petrol, up to 100k, from 2020` |
| 4 | 1:45 | Open a listing, go back | Filters applied on home |
| 5 | 2:00 | **Clear conversation** | UI + agent history reset |
| 6 | 2:15 | Sell via Copilot | `Selling a Seat Altea 2012, 180k km, diesel, 19k` |
| 7 | 3:00 | On `/sell`: fill generation, VIN, city, 1 photo → submit | Form prefilled by agent |
| 8 | 3:45 | RAG / FAQ | `How long do I have to edit a listing?` |
| 9 | 4:30 | Back to home + logo | Stack: React, FastAPI, Postgres/pgvector, LangGraph |

**Prompts to copy:**

- Buy: `Looking to buy petrol, up to 100k, from 2020`
- Sell: `Selling a Seat Altea 2012, 180k km, diesel, 19k`
- FAQ: `How long do I have to edit a listing?`
