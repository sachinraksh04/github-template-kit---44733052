
import json
import os
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from groq import GroqError

import planner as P
from llm import make_ask


# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Travel Itinerary Planner",
    page_icon="🧭"
)

st.title("Travel Itinerary Planner")

st.caption(
    "Plans use only the attractions in your CSV. "
    "Verify timings and fees before travel."
)


# --------------------------------------------------
# 2. UPLOAD CSV FILE
# --------------------------------------------------

file = st.file_uploader(
    "Upload attractions.csv",
    type=["csv"]
)

if file is None:
    st.info(
        "Upload a CSV to begin. "
        "A sample is available in data/attractions.csv."
    )
    st.stop()


# --------------------------------------------------
# 3. READ AND VALIDATE CSV
# --------------------------------------------------

# Initialize df before using it
df = None

try:
    file.seek(0)

    raw_df = pd.read_csv(file)

    # Validate uploaded CSV
    df = P.check_data(raw_df)

    # Check whether check_data returned a DataFrame
    if df is None:
        st.error(
            "CSV validation failed. "
            "Check the return statement in planner.py."
        )
        st.stop()

    if not isinstance(df, pd.DataFrame):
        st.error(
            "The CSV validation function did not return "
            "a valid Pandas DataFrame."
        )
        st.stop()

except (ValueError, pd.errors.ParserError,
        UnicodeDecodeError) as e:

    st.error(f"Cannot use this CSV file: {e}")
    st.stop()

except Exception as e:

    st.error(f"Unexpected error while loading CSV: {e}")
    st.stop()


# --------------------------------------------------
# 4. DISPLAY CSV DATA
# --------------------------------------------------

if df.empty:
    st.warning(
        "The uploaded CSV contains no valid attractions."
    )
    st.stop()

st.success(
    f"Successfully loaded {len(df)} attractions."
)

st.dataframe(
    df,
    hide_index=True,
    use_container_width=True
)


# --------------------------------------------------
# 5. USER INPUTS
# --------------------------------------------------

st.subheader("Plan Your Trip")

city = st.text_input(
    "City",
    placeholder=", ".join(
        sorted(df["city"].unique())[:4]
    )
)

left, right = st.columns(2)

n = left.number_input(
    "Number of Days",
    min_value=1,
    max_value=7,
    value=2,
    step=1
)

budget = right.number_input(
    "Entry-fee budget for the whole trip, per person (₹)",
    min_value=0,
    max_value=100000,
    value=1000,
    step=100
)

start = left.date_input(
    "Start Date",
    value=date.today() + timedelta(days=1)
)

interests = right.multiselect(
    "Interests (empty means all)",
    sorted(df["type"].unique())
)


# --------------------------------------------------
# 6. GENERATE TRAVEL ITINERARY
# --------------------------------------------------

if st.button("Plan my trip", type="primary"):

    st.session_state.pop("result", None)

    if not city.strip():
        st.warning("Please enter a city name.")
        st.stop()

    # Filter attractions
    places = P.filter_places(
        df,
        city,
        interests,
        budget
    )

    if places.empty:
        st.warning(
            "No attractions match your preferences. "
            "Check the city name, add interests "
            "or increase your budget."
        )
        st.stop()

    # --------------------------------------------------
    # 7. GET GROQ API KEY
    # --------------------------------------------------

    key = None

    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        key = None

    if not key:
        key = os.getenv("GROQ_API_KEY")

    if not key:
        st.error(
            "GROQ_API_KEY is missing. "
            "Add it to your environment or Streamlit Secrets."
        )
        st.stop()

    # Generate dates
    days = P.weekdays(start, n)

    # --------------------------------------------------
    # 8. GENERATE ITINERARY USING AI
    # --------------------------------------------------

    try:

        ask = make_ask(key)

        with st.spinner("Planning your trip and checking rules..."):

            plan, tries = P.make_plan(
                ask,
                P.prompt("plan_v2.txt"),
                places,
                days,
                budget
            )

    except GroqError as e:

        st.error(f"Groq API error: {e}")
        st.stop()

    except ValueError as e:

        st.error(f"Planning error: {e}")
        st.stop()

    # --------------------------------------------------
    # 9. GENERATE AI SUMMARY
    # --------------------------------------------------

    names = [
        P.day_table(d, places)["attraction"].tolist()
        for d in plan["days"]
    ]

    try:

        summary = ask(
            P.prompt("summary.txt"),
            json.dumps({
                "city": city.strip(),
                "days": names
            }),
            False
        ).strip()

        if not summary:
            summary = f"A {n}-day trip to {city.strip()}."

    except GroqError:

        summary = f"A {n}-day trip to {city.strip()}."

        st.warning(
            "The AI summary could not be generated. "
            "A basic summary is displayed instead."
        )

    # --------------------------------------------------
    # 10. SAVE RESULT IN SESSION STATE
    # --------------------------------------------------

    st.session_state.result = (
        city.strip(),
        plan,
        places,
        [
            start + timedelta(days=i)
            for i in range(n)
        ],
        summary,
        tries
    )


# --------------------------------------------------
# 11. DISPLAY GENERATED ITINERARY
# --------------------------------------------------

if "result" in st.session_state:

    (
        city,
        plan,
        places,
        dates,
        summary,
        tries
    ) = st.session_state.result

    st.divider()

    st.subheader("Your Travel Itinerary")

    st.success(
        f"Plan passed the hours, opening-day and "
        f"budget checks (attempt {tries})."
    )

    st.write(summary)

    total = 0

    # Display each day
    for d, day in zip(plan["days"], dates):

        t = P.day_table(d, places)

        day_cost = t["entry_fee"].sum()
        total += day_cost

        with st.container(border=True):

            st.subheader(
                f"Day {d['day']}, {day:%a %d %b}"
            )

            a, b = st.columns(2)

            a.metric(
                "Entry Cost",
                f"₹{day_cost:,.0f}"
            )

            b.metric(
                "Visit Hours",
                f"{t['visit_hours'].sum():g} / {P.MAX_HOURS}"
            )

            if t.empty:

                st.write("Free day.")

            else:

                st.dataframe(
                    t[
                        [
                            "attraction",
                            "type",
                            "visit_hours",
                            "entry_fee"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True
                )

            st.write(d["notes"])

    # --------------------------------------------------
    # 12. TOTAL TRIP COST
    # --------------------------------------------------

    st.divider()

    st.metric(
        "Total Entry Cost Per Person",
        f"₹{total:,.0f}"
    )

    # --------------------------------------------------
    # 13. DOWNLOAD ITINERARY
    # --------------------------------------------------

    itinerary_text = P.to_text(
        city,
        plan,
        places,
        dates,
        summary
    )

    st.download_button(
        label="Download Itinerary",
        data=itinerary_text,
        file_name="itinerary.txt",
        mime="text/plain"
    )
