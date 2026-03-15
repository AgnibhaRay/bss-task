/*
  Week-over-week sentiment delta report.

  The idea is simple: for each ticker, compare this week's average composite
  score to last week's. Flag anything that moved more than 15 points either
  way, and surface the biggest movers first.

  We break it into two CTEs so each step is easy to reason about:
    1. Roll up daily scores into weekly averages
    2. Use LAG() to grab last week's number alongside this week's
  Then the final SELECT just does the math and filtering.
*/

-- first, average out daily scores into one number per ticker per week
WITH weekly AS (
    SELECT
        ticker,
        DATE_TRUNC('week', date)                  AS week_start,
        AVG(composite_score)                       AS avg_composite
    FROM sentiment_scores
    GROUP BY ticker, DATE_TRUNC('week', date)
),

-- now line up each week next to the one before it
with_lag AS (
    SELECT
        ticker,
        week_start,
        avg_composite                              AS current_week_score,
        LAG(avg_composite) OVER (
            PARTITION BY ticker
            ORDER BY week_start
        )                                          AS last_week_score
    FROM weekly
)

-- finally, grab just the current week, compute the delta, and flag big swings
SELECT
    ticker,
    ROUND(current_week_score::numeric, 2)          AS current_week_score,
    ROUND(last_week_score::numeric, 2)             AS last_week_score,
    ROUND((current_week_score - last_week_score)::numeric, 2)
                                                   AS wow_delta,
    CASE
        WHEN ABS(current_week_score - last_week_score) > 15
            THEN TRUE
        ELSE FALSE
    END                                            AS exceeds_threshold
FROM with_lag
WHERE
    week_start = DATE_TRUNC('week', CURRENT_DATE)  -- only this week
    AND last_week_score IS NOT NULL                 -- need a prior week to compare against
ORDER BY ABS(current_week_score - last_week_score) DESC
LIMIT 20;
