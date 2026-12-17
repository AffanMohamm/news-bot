from database import init_db, get_connection


def main():
    init_db()

    with get_connection() as conn:
        conn.execute("DELETE FROM articles")

        try:
            conn.execute("DELETE FROM sqlite_sequence WHERE name='articles'")
        except Exception:
            pass

        total = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    print("Dashboard SQLite data cleared.")
    print(f"Total records now: {total}")
    print("Old Excel history removed from website database.")
    print("From now, only newly collected newsbot data should appear.")


if __name__ == "__main__":
    main()
