# Travel Itinerary Planner (AI-21)

**Live app:** ADD_YOUR_STREAMLIT_LINK

## Problem and dataset
Build a realistic day-wise itinerary using only attractions in a CSV.
`data/attractions.csv` is a synthetic dataset (80 rows, 10 cities). Place names are real, but fees, hours and open days are illustrative and unverified.

## Run
    pip install -r requirements.txt
    cp .env.example .env        # add your Groq key
    streamlit run app.py

## AI workflow
1. Validate the CSV, then filter by city, interests and budget with pandas.
2. Send only the filtered rows (id, name, type, hours, fee, allowed day numbers).
3. The model returns JSON: day, places (ids), notes (tips).
4. Python checks ids, repeats, 8-hour limit, open days and budget. A failed plan is rejected and regenerated (3 tries).
5. A second prompt writes the summary. All totals are computed with pandas.

Prompts are in `prompts/`. Budget means total entry fees per person for the whole trip.

**Model:** `openai/gpt-oss-120b` (change with `GROQ_MODEL`)

## Test results
`python run_tests.py` writes `test-log.md` (12 offline logic tests).
`python run_tests.py --live` writes `live-test-log.md` (10 inputs through Groq).

## Improvement and re-test
Change: `plan_v2.txt` adds a self-check of hours, fees and allowed days.
The live test compares both prompts. Count first-try passes for each and record them here:

- v1 first-try passes: TODO
- v2 first-try passes: TODO
- Did it help? TODO (report honestly, including "no difference")

## Responsible AI
- Places outside the dataset are rejected by code.
- Fees, hours and totals shown come from the CSV. The AI's tips and summary are free text, so review them.
- The app and the download tell users to verify timings before travel.
- No personal or confidential data is used.

## Deploy
Push to GitHub, create an app on share.streamlit.io with `app.py`, and add `GROQ_API_KEY = "..."` under Secrets.
