from database import init_db, get_connection

CENTRAL_SEZ_CATEGORIES = [
    "KASEZ - Kandla SEZ",
    "SEEPZ - Mumbai",
    "NSEZ - Noida",
    "CSEZ - Cochin",
    "VSEZ - Visakhapatnam",
    "FSEZ - Falta",
]

def main():
    init_db()

    with get_connection() as conn:
        cols = [row[1] for row in conn.execute("PRAGMA table_info(articles)").fetchall()]

        where_parts = []
        params = []

        if "category" in cols:
            placeholders = ",".join(["?"] * len(CENTRAL_SEZ_CATEGORIES))

            where_parts.append(
                f"""
                (
                    category LIKE 'FTA - %'
                    OR category LIKE 'MEPZ / TAP - %'
                    OR category LIKE 'India - %'
                    OR category IN ({placeholders})
                )
                """
            )

            params.extend(CENTRAL_SEZ_CATEGORIES)

        if "raw_text" in cols:
            where_parts.append(
                """
                (
                    raw_text = 'FTA Desk'
                    OR raw_text = 'MEPZ TAP Desk'
                    OR raw_text = 'India Desk'
                    OR raw_text = 'Central SEZ Desk'
                )
                """
            )

        if not where_parts:
            print("No known desk columns found. Nothing deleted.")
            return

        where_sql = " OR ".join(where_parts)

        before = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

        deleted = conn.execute(
            f"DELETE FROM articles WHERE {where_sql}",
            params,
        ).rowcount

        after = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    print("Old desk collector records cleaned.")
    print(f"Deleted rows: {deleted}")
    print(f"Before: {before}")
    print(f"After: {after}")

if __name__ == "__main__":
    main()
