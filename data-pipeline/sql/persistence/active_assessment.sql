-- Internal parameterized query (psycopg parameter syntax), no public endpoint.
SELECT *
FROM risk_private.active_risk_cell_assessments
WHERE h3_cell = %(h3_cell)s;
