# Cinner

A movie discovery app built around a personalized recommendation engine: it learns what a user likes from their ratings, favorites, and watch history, and scores every movie against that learned taste — a **Match %** (how well it fits) and a **Predicted Rating** (what they'd likely rate it), both computed on demand rather than precomputed for the whole catalog.

## Stack and architecture

```
Next.js (React, App Router)  →  FastAPI (Python)  →  Supabase Postgres
                                       ↓
                              TMDB (catalog/metadata)  +  OMDb (IMDb/RT ratings)
```

- **Frontend** — Next.js/React, TypeScript, Tailwind CSS. Talks to the backend only over HTTP; it never touches the database or third-party APIs directly.
- **Backend** — FastAPI. Owns all application logic: auth verification, the recommendation engine, and every read/write to Postgres. A single pooled `asyncpg` connection pool (`asyncpg.create_pool`, sized 1–10) is created once at startup and reused across requests — opening a fresh connection per request was an early, measured latency problem (multi-second overhead on every call to the remote Supabase instance), fixed by pooling.
- **Where to watch** — `GET /movies/{id}/watch-providers?country=IL` returns JustWatch's streaming/rent/buy availability via TMDB, cached in memory for an hour and never stored. TMDB's terms require crediting JustWatch wherever it's shown. The default country comes from Vercel's IP country header (`frontend/app/api/country`), falling back to the browser's language.
- **Database** — Supabase-hosted Postgres. Tables of note: `profiles`, `movies` (a local cache of TMDB/OMDb data), `ratings`, `favorites`, `watched`, `watchlist`, `match_calculations`, `events`. The interaction tables (`ratings`, `favorites`, `watched`, `watchlist`) all use a composite primary key on `(user_id, movie_id)`, which keeps the recommendation engine's per-user lookups index-backed without any extra indexes.
- **Accounts** — People sign up with a username and password only. Supabase Auth requires an email, so the frontend gives each username a made-up address (`<username>@users.cinner.invalid`) that can't receive mail; its uniqueness keeps usernames unique regardless of capitals. "Confirm email" must therefore stay off in Supabase, and passwords can't be reset by email. Older accounts still log in with their real email. `ProfileGate` sends anyone whose sign-up was interrupted to `/choose-username`, and `DELETE /account` removes a user's rows and their login in one transaction.
- **Auth** — Supabase Auth issues JWTs; the frontend attaches them as `Authorization: Bearer <token>`. The backend verifies them itself, statelessly, against Supabase's published JWKS (`app/auth.py`, via `PyJWT`) — no session state or shared secret, no round trip to Supabase per request.
- **Movie data** — TMDB is the catalog (search, metadata, discovery). Ratings shown to users prefer real IMDb/Rotten Tomatoes numbers from OMDb when available, falling back to TMDB's own rating, labelled as TMDB. A movie is saved the first time it's opened, so each one normally costs a single OMDb request. When OMDb is down or its daily limit is used up, movies still open and save, and their missing ratings are filled in on a later view.

## The recommendation engine

This is the part of the project worth explaining carefully, since it's the main technical differentiator.

### Representing movies and taste as vectors

Every movie is encoded into a fixed-length numeric vector (`app/recommendations/vectorize.py`) made of six blocks: genres, keywords, era (release year, spread over nearby decades), cast, director and language. Cast, director and keywords use the *hashing trick* — each name or tag is hashed into one of 256 buckets, so new actors and keywords never require retraining or an ever-growing vocabulary.

Each block is scaled to length 1 before its weight is applied (genres, keywords and era ×3; cast, director and language ×1). That makes the cosine similarity of two movies a plain weighted average of "how alike are the genres, the keywords, the era…". It also fixes a real bug found by offline testing: without it, every extra keyword made a movie's vector longer and its similarity to everything lower, and since famous movies have the most keywords, the best-known movies got the lowest Match %.

A user's **taste vector** (`app/recommendations/taste.py`) is a weighted average of the vectors of every movie they've interacted with: ratings (weighted by how far above or below that person's usual rating they are, so a bad rating pulls the vector *away* from that movie, not just less toward it), favorites (full weight, a deliberate choice with no ambiguity), watched-but-unrated (a mild positive signal), watchlist (weaker still — interest without confirmation), and taste-quiz answers (encoded as a synthetic "movie" in the same vector space that counts as much as two favorites, so real behavior soon outweighs a one-time answer). A movie that shows up under more than one signal — e.g. both rated and favorited — counts once, at whichever signal is strongest, so they can't double-count.

### The taste quiz

New users get five questions after signing up (`app/taste_quiz.py`), all skippable: movies they love, genres they enjoy, genres they never want to see, eras, and languages. Loved movies count as favorites in the taste vector (the first five also fill the profile's favorites). Genres, eras and languages steer both the vector and which candidates For You fetches. Genres to avoid and unchosen languages are firm answers: For You leaves those movies out, and Match % is multiplied by 0.25 or 0.75 on their own pages, with the reason shown. These factors and the quiz's weight are hand-picked and were not part of the offline evaluation below. The answers live in `profiles`; run `backend/sql/taste_quiz.sql` once in Supabase **before** deploying. Without it the site still works, but the quiz can't be saved and isn't offered at login.

### Scoring: Match % and Predicted Rating

These are two deliberately separate numbers (`app/recommendations/score.py`):

- **Match %** is the cosine similarity between a user's taste vector and a movie's vector, plus 0.25 × the movie's worldwide rating, stretched onto 0–100. Similarity alone can't tell a great heist movie from a terrible one, and a rating alone isn't personal; together they beat either one.
- **Predicted Rating** starts from the movie's worldwide rating (IMDb when OMDb has it, else TMDB, pulled toward a neutral prior when few people voted), adds how generous this user usually is compared with everyone else, and then adds a small per-user Ridge regression (`scikit-learn`, from 5 ratings on) that learns only what is left over: what this person likes more or less than the crowd does.
- Users with fewer than 5 ratings get the same starting point, nudged by at most half a point by Match %, rather than a model with nothing to learn from.

Match %/Predicted Rating on an individual movie page (`GET /movies/{id}/match`) is computed only when the user explicitly requests it — not automatically for every movie viewed.

### Building "For You"

The **For You** page (`app/recommendations/foryou.py`) is where personalized recommendations actually live. Rather than scoring the entire catalog, it leans on TMDB's own `/discover` and `/recommendations` endpoints to produce a handful of already-relevant candidate pools (by genre, by "people who liked your favorites also liked…", etc.), fits the user's taste vector and rating model once per page load, and scores each pool against it — so the expensive parts happen once, not once per candidate. Candidate genre/era filtering is driven by *actual recent behavior* (recent favorites and highly-rated movies), not just a one-time onboarding answer, so a taste that's shifted since signup isn't stuck with stale filters. A hard quality floor (real rating + minimum vote count) keeps the "Highest Match" and "Rate Highly" sections from surfacing movies that merely overlap on paper with a user's taste but are genuinely poorly received, and a diversification pass caps how many results from one franchise/collection can appear together, so a page doesn't read as five variations of the same series.

**Pick a Movie for Me** (`app/recommendations/pickforme.py`) is a separate, intentionally simpler surface — a quiz (genre, era, mood, time available) answered fresh each visit, independent of stored profile data, that maps mood to a small set of extra genres (e.g. "stressed" leans toward comfort genres, not more of the same mood) and applies the same quality/diversity logic. Logged-in users additionally get Match %/Predicted Rating on each pick, computed the same way as everywhere else.

### Why this design, not something fancier

The engine deliberately avoids "ML for its own sake." Cosine similarity and a small regularized linear regression are enough to produce genuinely personalized results while staying fully explainable: every score can be decomposed into which genres matched, which actor or director overlaps with a favorite, and how much personal history backs the number.

### Offline evaluation

There are no real users yet, so the engine was tested on public data: [MovieLens 32M](https://grouplens.org/datasets/movielens/32m/) ratings (F. M. Harper and J. A. Konstan, 2015, [doi:10.1145/2827872](https://doi.org/10.1145/2827872)) joined to TMDB/IMDb movie details. Each simulated user starts like a new Cinner user, with 5 favorites. Design choices were made on 3,000 users; the numbers below come from a single run on 3,000 different users.

| | Previous engine | Sort by rating | Current engine |
|---|---|---|---|
| A liked movie lands in the top 8 of 50, others equally popular (chance = 16%) | 28% | 39% | **53%** |
| Same, others picked at random | 18% | 79% | **86%** |
| Top 8 of a simulated For You pool that the user is known to like | 9% | 28% | **33%** |
| Ranks a liked movie above a disliked one (chance = 50%) | 52% | 67% | **68%** |
| Predicted Rating error with 20 ratings (points out of 10, lower is better) | 1.40 | 1.48 | **1.27** |

What this does not show: MovieLens users are not Cinner users, and a rating is not the same as enjoying a recommendation. Telling apart movies someone chose to watch is hard, and there the gain over plain rating is small. In the random test, simply sorting by vote count also scores 86%. MovieLens is licensed for research, not commercial use, so none of its data is in the app, and the weights above are hand-picked round numbers rather than values trained on it.

A second harness (`app/recommendations/evaluate.py`, run with `python -m app.recommendations.evaluate`) runs leave-one-out tests against the app's own database, for when there are enough real accounts.

## Testing

`backend/tests/` covers the recommendation engine's actual behavior, not just endpoint status codes: Match %/Predicted Rating math (bounds, cold-start users, generous raters, extreme inputs), taste-vector construction (conflicting signals resolving to the stronger one, missing data handled without error), the movie vectorizer, and the franchise-diversification logic. Run with:

```bash
cd backend
source .venv/bin/activate   # or your own virtualenv
pip install -r requirements.txt
pytest
```

## Running locally

**Backend**

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL, SUPABASE_URL, TMDB_ACCESS_TOKEN, OMDB_API_KEY
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env.local   # fill in NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY
npm run dev
```

The frontend defaults to `http://localhost:8000` for the API and expects the backend's CORS `ALLOWED_ORIGINS` (comma-separated) to include wherever it's actually served from (`http://localhost:3000` by default) — both are environment-driven for anything beyond local dev.

## Project structure

```
backend/
  app/
    main.py               FastAPI app, routes, request/response models
    auth.py                Supabase JWT verification (JWKS-based)
    tmdb.py                 TMDB API client + local movie cache
    omdb.py                 OMDb API client (IMDb/RT ratings)
    movie_lists.py         Hourly-cached trending/top-rated/popular lists
    featured.py            Homepage poster wall selection
    feedback.py            Feedback form endpoint (table: sql/feedback.sql)
    taste_quiz.py          New-user taste quiz (columns: sql/taste_quiz.sql)
    recommendations/
      answers.py             What the taste-quiz answers say about a movie
      vectorize.py          Movie -> feature vector
      taste.py              User interactions -> taste vector
      score.py              Match % and Predicted Rating
      foryou.py             "For You" page: candidate pools + scoring
      pickforme.py           "Pick a Movie for Me" quiz logic
      diversity.py           Franchise/collection diversification
      era.py                 Onboarding era answer -> date range
      evaluate.py            Standalone offline evaluation harness
  tests/                   pytest suite

frontend/
  app/                     Next.js App Router pages (one folder per route)
  components/              Shared UI components
  lib/                     Supabase client, API base URL
```

## Known limitations

- The engine has been validated on public MovieLens data, not yet on real Cinner users (see *Offline evaluation*).
- No CI pipeline is set up; tests run locally via `pytest`.
